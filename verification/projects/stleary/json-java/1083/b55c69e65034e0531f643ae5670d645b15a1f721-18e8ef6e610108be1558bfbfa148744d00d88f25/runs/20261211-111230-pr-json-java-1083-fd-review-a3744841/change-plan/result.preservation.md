## Preservation review

- Registered checks [5 established](#claim-74f1f9296964628ccf6d7ebf).
- Control checks [1 established](#claim-5ce85a22b32d6273531ff886).
- Allowed differences [intent](#claim-74f1f9296964628ccf6d7ebf), [reverse](#claim-1d555841cb257795a79b6256), [slash](#claim-3c1f9c84df01410d1146c92c).
  [intent](#claim-74f1f9296964628ccf6d7ebf) applies {"allowedChanges": [{"expectedNew": {"return": "#/%7E01/%7E00 → forward"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2d695f61d895a2cf7e5aa427176d8d7a8bbc416d59643a87f5fbe42b5bfe9685"}.
  [reverse](#claim-1d555841cb257795a79b6256) applies {"allowedChanges": [{"expectedNew": {"return": "#/%7E00/%7E01 → reverse"}, "input": 0}]}. Source {"kind": "selected claim", "record": "53a4525000e1444e684c91c6bcd8fe29ae65e9b93346aacad6060fe1a1d1650e"}.
  [slash](#claim-3c1f9c84df01410d1146c92c) applies {"allowedChanges": [{"expectedNew": {"return": "#/%7E1 → slash"}, "input": 0}]}. Source {"kind": "selected claim", "record": "aca1ac7330481489062cf1ea38a5d20a3b70452139d319dae8461b76d71d516b"}.
- Established [intent](#claim-74f1f9296964628ccf6d7ebf). Serialize the ordered literal tokens ("~1","~0") and query the resulting fragment.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-74f1f9296964628ccf6d7ebf"></a>
**intent** · supplied deployments · established

The observation is Serialize the ordered literal tokens ("~1","~0") and query the resulting fragment..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "#/%7E01/%7E00 → forward"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2d695f61d895a2cf7e5aa427176d8d7a8bbc416d59643a87f5fbe42b5bfe9685"}.
The domain is [{"args": ["intent"], "expected": {"return": "#/%7E1/%7E0 → forward alias"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Serialize the ordered literal tokens (\"~1\",\"~0\") and query the resulting fragment."].

[Original evidence](<receipts/d2ceb7245c25a23028ce849534fe694192fef8ff756da3942e233860945b26ac.json>).

<a id="claim-1d555841cb257795a79b6256"></a>
**reverse** · supplied deployments · established

The observation is Repeat the intent history changing only token order to ("~0","~1")..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "#/%7E00/%7E01 → reverse"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "53a4525000e1444e684c91c6bcd8fe29ae65e9b93346aacad6060fe1a1d1650e"}.
The domain is [{"args": ["reverse"], "expected": {"return": "#/%7E0/%7E1 → reverse alias"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat the intent history changing only token order to (\"~0\",\"~1\")."].

[Original evidence](<receipts/ad5eeb374b28bc7c914d20cf1eed4e6a4058672ab96c5502d3948904ee5da2b8.json>).

<a id="claim-5ce85a22b32d6273531ff886"></a>
**ordinary** · supplied deployments · established

The observation is Serialize ("stable","id") and query the fragment..
The recorded intent is preserve, supplied by {"kind": "control", "record": "ccca28141f50017bfa5b7a7a5997d6300df595a2562d3a96c5085d532fad564b"}.
The domain is [{"args": ["ordinary"], "expected": {"return": "#/stable/id → control"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Serialize (\"stable\",\"id\") and query the fragment."].

[Original evidence](<receipts/ea07b2a31a35a41b8abe71c045816d2264e07f239a2e66ffd33c64049974fcfd.json>).

<a id="claim-3c1f9c84df01410d1146c92c"></a>
**slash** · supplied deployments · established

The observation is On a fresh object put "slash" at literal key "/" and put a nested object at key "" containing "split" at key "". Serialize the single literal token "/" and query the fragment..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "#/%7E1 → slash"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "aca1ac7330481489062cf1ea38a5d20a3b70452139d319dae8461b76d71d516b"}.
The domain is [{"args": ["slash"], "expected": {"return": "#/%2F → split"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh object put \"slash\" at literal key \"/\" and put a nested object at key \"\" containing \"split\" at key \"\". Serialize the single literal token \"/\" and query the fragment."].

[Original evidence](<receipts/5ee06e94fe469e5acc7e44a8d523133de5ec81cf030343b610514e341b691dd1.json>).

<a id="claim-176ebd3d71ad809e6203824a"></a>
**space** · supplied deployments · established

The observation is Build the single token "a b", serialize it, then query that emitted fragment with an independent URI reader: use java.net.URI.create(fragment).getFragment(), prefix nothing, and pass that decoded plain pointer to doc.query..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "b3557b2d117b4ddb44dee8cb3cf2045ea9ceac54814d376311d92c9186a6901b"}.
The domain is [{"args": ["space"], "expected": {"return": "#/a+b → plus"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Build the single token \"a b\", serialize it, then query that emitted fragment with an independent URI reader: use java.net.URI.create(fragment).getFragment(), prefix nothing, and pass that decoded plain pointer to doc.query."].

[Original evidence](<receipts/5dc30913e7b9d91b874496bf0570b41c573b7ff998a89508a45833e9753d60cd.json>).

<a id="claim-5bf734e8405f74be8ef20b86"></a>
**plus** · supplied deployments · established

The observation is Supply the external fragment "#/a+b" directly to doc.query on the same two literal keys..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ad777ca8be124fe5b80ee1002e0b8a4443e1b8ea8a1d12f7d38c37b310d6a8b6"}.
The domain is [{"args": ["plus"], "expected": {"return": "space"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply the external fragment \"#/a+b\" directly to doc.query on the same two literal keys."].

[Original evidence](<receipts/ce2f14fe89db13e44fc761130aa4a3f931eb2f0778c606492b870b265d363598.json>).


<a id="entries"></a>
### Public entries

<a id="entry-fdaf6a8f6c727bc409910655"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

