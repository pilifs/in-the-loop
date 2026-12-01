## Preservation review

- Registered checks [3 established](#claim-1f2ab54fe1e47a7095b735e3).
- Control checks [1 established](#claim-5e5c89091e65aa6e225029ae).
- Allowed differences [q1](#claim-1f2ab54fe1e47a7095b735e3), [q2](#claim-477b4943a4626856477aa625), [q4](#claim-41503c4c64ed989a7cc44eaf).
  [q1](#claim-1f2ab54fe1e47a7095b735e3) applies {"allowedChanges": [{"expectedNew": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "16e718156a5d804a9fe9bb2889ffaeeb06b072ba1041136ac92657133e11e6d2"}.
  [q2](#claim-477b4943a4626856477aa625) applies {"allowedChanges": [{"expectedNew": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b6a1a49e7aab1c1080cee8f9b47a14dd28ad6cc64af5e2f7a9459ad367d80b8f"}.
  [q4](#claim-41503c4c64ed989a7cc44eaf) applies {"allowedChanges": [{"expectedNew": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "759df9c018a931aafd39b8b203fc8f63904c01518a9d9993856994ca80e2575d"}.
- Established [q1](#claim-1f2ab54fe1e47a7095b735e3). Use the checked-in selector, with U unavailable
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-1f2ab54fe1e47a7095b735e3"></a>
**q1** · supplied deployments · established

The observation is Use the checked-in selector, with U unavailable.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "16e718156a5d804a9fe9bb2889ffaeeb06b072ba1041136ac92657133e11e6d2"}.
The domain is [{"args": ["1"], "expected": {"return": "[PREFERRED:all]|[success:T, error:U]|[1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the checked-in selector, with U unavailable"].

[Original evidence](<receipts/a369424ed8aa5b0c516579706ef0dd094524083025d7efffe12c6dc2eecef7cb.json>).

<a id="claim-477b4943a4626856477aa625"></a>
**q2** · supplied deployments · established

The observation is Reverse only the mock response's source insertion order to U then T, filtering by the same selector.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b6a1a49e7aab1c1080cee8f9b47a14dd28ad6cc64af5e2f7a9459ad367d80b8f"}.
The domain is [{"args": ["2"], "expected": {"return": "[PREFERRED:all]|[success:T, error:U]|[1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the mock response's source insertion order to U then T, filtering by the same selector"].

[Original evidence](<receipts/f06a5376af5dcadc6f49f4472fb888d67f689273c658a7ba14b77d28900214c6.json>).

<a id="claim-5e5c89091e65aa6e225029ae"></a>
**q3** · supplied deployments · established

The observation is Supply the same explicit T selector on both pins with U unavailable.
The recorded intent is preserve, supplied by {"kind": "control", "record": "0f29b6095bba4d54b2feadba52767bca8b33fad5225c4b7d36f14e856a221047"}.
The domain is [{"args": ["3"], "expected": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the same explicit T selector on both pins with U unavailable"].

[Original evidence](<receipts/3afde45a6d7eddf7463f839ca6522606f78630fc9d3020ec59fcf9471bbbb3a2.json>).

<a id="claim-41503c4c64ed989a7cc44eaf"></a>
**q4** · supplied deployments · established

The observation is Keep the intent fixture and selectors. Give U an ElectionNotNeededException, indicating its preferred leader is already elected.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "759df9c018a931aafd39b8b203fc8f63904c01518a9d9993856994ca80e2575d"}.
The domain is [{"args": ["4"], "expected": {"return": "[PREFERRED:all]|[success:T, noop:U]|[0]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the intent fixture and selectors. Give U an ElectionNotNeededException, indicating its preferred leader is already elected"].

[Original evidence](<receipts/7862533762c2fbac9266b076e4ef9ee12e43bb21d19eab614c7ea735f1286471.json>).


<a id="entries"></a>
### Public entries

<a id="entry-72de92cc9854d1518027bec4"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

