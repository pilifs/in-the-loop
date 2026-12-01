## Preservation review

- Registered checks [3 established](#claim-af7d0d9cf8b6fdbb587dbe05).
- Control checks [1 established](#claim-b8b73ba3f54f62763ebccb7f).
- Allowed differences [q1](#claim-af7d0d9cf8b6fdbb587dbe05).
  [q1](#claim-af7d0d9cf8b6fdbb587dbe05) applies {"allowedChanges": [{"expectedNew": {"return": "null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2cda0ddd8a0e74a5a30c5f4dde92b33dc96de86f03e43d738ddf331f744ae604"}.
- Established [q1](#claim-af7d0d9cf8b6fdbb587dbe05). Registered BigDecimal.class with null logical type
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-af7d0d9cf8b6fdbb587dbe05"></a>
**q1** · supplied deployments · established

The observation is Registered BigDecimal.class with null logical type.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2cda0ddd8a0e74a5a30c5f4dde92b33dc96de86f03e43d738ddf331f744ae604"}.
The domain is [{"args": ["1"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Registered BigDecimal.class with null logical type"].

[Original evidence](<receipts/0eed90ac8647891e9b37364597b45e7d6436517d5215aacb72049d71a40ff558.json>).

<a id="claim-4f507273024b0a00885382af"></a>
**q2** · supplied deployments · established

The observation is Change only the logical-type argument to decimal(8,2).
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "7123cc7877c02ec2c0979970b2219d1b6e1449adfe91e614b07043baadf13bcb"}.
The domain is [{"args": ["2"], "expected": {"return": "same"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the logical-type argument to decimal(8,2)"].

[Original evidence](<receipts/367c47dc9913605edf31e0b350883e8717d102e8bda7e552f2df7e52e1a05686.json>).

<a id="claim-b8b73ba3f54f62763ebccb7f"></a>
**q3** · supplied deployments · established

The observation is A locally declared empty marker class with no registration, null type.
The recorded intent is preserve, supplied by {"kind": "control", "record": "a127357429909776854a3d17d9f15f963b0c9a93b01942cc932a19bffa8122d6"}.
The domain is [{"args": ["3"], "expected": {"return": "null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "A locally declared empty marker class with no registration, null type"].

[Original evidence](<receipts/fff9f35b0edd2554a23dc03fea5dc0c227223a2033a4ea18bb2f46d7ba694dd7.json>).

<a id="claim-6ddf8f02ab2cba559622f52a"></a>
**q4** · supplied deployments · established

The observation is After the intent lookup (catch the parent's exception), read getConversionFor(decimal(8,2)) and then getConversionFor(null) on that same data model.
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "11724276bc9cfb302364659f0e392f1ca4760fac5fa45b55a448896859aca040"}.
The domain is [{"args": ["4"], "expected": {"return": "true|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After the intent lookup (catch the parent's exception), read getConversionFor(decimal(8,2)) and then getConversionFor(null) on that same data model"].

[Original evidence](<receipts/30ff0129b363901736feefc29c68587d64808f9a0d31728685bb13722f2806b7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-10b9634efd01a40eab4965af"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

