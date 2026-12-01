## Preservation review

- Registered checks [3 established](#claim-69f0756f0ea97db6f9381a30).
- Control checks [1 established](#claim-2157451a799fffad38ca342e).
- Allowed differences [q1](#claim-69f0756f0ea97db6f9381a30), [q2](#claim-fe747a4fbfdeb4ebc317b05b), [q4](#claim-a072803923b2af09f6d95636).
  [q1](#claim-69f0756f0ea97db6f9381a30) applies {"allowedChanges": [{"expectedNew": {"return": "xaxb,x,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "7710ee43bdbc71aa383a15199bf9186695c400745f2fd5bad4117cbbb3105442"}.
  [q2](#claim-fe747a4fbfdeb4ebc317b05b) applies {"allowedChanges": [{"expectedNew": {"return": "axbx,x,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c751d57e8f009ca451c828b1e143e7235904846ac590498ef5330e0996adbcb8"}.
  [q4](#claim-a072803923b2af09f6d95636) applies {"allowedChanges": [{"expectedNew": {"return": "yaxb,x,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f40e588513acf741a692ee00337027794b1ef120402b789609c47e6ba06eadf9"}.
- Established [q1](#claim-69f0756f0ea97db6f9381a30). Call before(source) on the two paragraphs.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-69f0756f0ea97db6f9381a30"></a>
**q1** · supplied deployments · established

The observation is Call before(source) on the two paragraphs..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "xaxb,x,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "7710ee43bdbc71aa383a15199bf9186695c400745f2fd5bad4117cbbb3105442"}.
The domain is [{"args": ["1"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call before(source) on the two paragraphs."].

[Original evidence](<receipts/3412a3c0c352568c536dc028ec333effd7d0f230d6fc55ff94a1b515b6de6003.json>).

<a id="claim-fe747a4fbfdeb4ebc317b05b"></a>
**q2** · supplied deployments · established

The observation is Reverse only the relative insertion direction, using after(source) on the same selection in a fresh document..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "axbx,x,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c751d57e8f009ca451c828b1e143e7235904846ac590498ef5330e0996adbcb8"}.
The domain is [{"args": ["2"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the relative insertion direction, using after(source) on the same selection in a fresh document."].

[Original evidence](<receipts/b7776ade8a30da3a9166ed60471cadfb298864a472d12262024a2b905808fcc3.json>).

<a id="claim-2157451a799fffad38ca342e"></a>
**q3** · supplied deployments · established

The observation is Use the established before(String) overload with "<i>x</i>" on both paragraphs..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4d341236e9da0c8417646a8a646854e801d675fd872274e805af03457f542d0f"}.
The domain is [{"args": ["3"], "expected": {"return": "xaxb,x,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the established before(String) overload with \"<i>x</i>\" on both paragraphs."].

[Original evidence](<receipts/4d83877c3203cf4694be75e89b22069bdded2893bd670f43f9cb59718f96fc9a.json>).

<a id="claim-a072803923b2af09f6d95636"></a>
**q4** · supplied deployments · established

The observation is Change the first clone’s text to y. Verify the second clone and original by identity and child text..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "yaxb,x,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f40e588513acf741a692ee00337027794b1ef120402b789609c47e6ba06eadf9"}.
The domain is [{"args": ["4"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change the first clone’s text to y. Verify the second clone and original by identity and child text."].

[Original evidence](<receipts/260acc3f9a6d148ea25cfe04b7c18ed251bcef0d9b7d7d644abf7533548b9d07.json>).


<a id="entries"></a>
### Public entries

<a id="entry-7b4c8543c13d659b7bf62129"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

