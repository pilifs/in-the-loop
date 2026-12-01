## Preservation review

- Registered checks [3 established](#claim-5577b5cb9246afdbf29f0161).
- Control checks [1 established](#claim-039ac5bf57d9651e1f0aba80).
- Allowed differences [q1](#claim-5577b5cb9246afdbf29f0161), [q2](#claim-2885bb8ba2a8a76c19e0abd3), [q4](#claim-169f9cec2546c893bb1d6ead).
  [q1](#claim-5577b5cb9246afdbf29f0161) applies {"allowedChanges": [{"expectedNew": {"return": "[0, 127, 128, 255, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b4628b514fd07f9e753d8af8ecd1e8573cdeff041635905b1464cd6c660634ee"}.
  [q2](#claim-2885bb8ba2a8a76c19e0abd3) applies {"allowedChanges": [{"expectedNew": {"return": "[255, 128, 127, 0, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "451f64583442d7211b6d75a9e528c3f8cbc9c6e9ed09b051ec11131e51432a51"}.
  [q4](#claim-169f9cec2546c893bb1d6ead) applies {"allowedChanges": [{"expectedNew": {"return": "[0, 127, 128, 255]|[0, 127, 128, 255, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e743d17e0b9077f59f47f6066cbee55a8d977e120d988cb0ae1111a9e2268997"}.
- Established [q1](#claim-5577b5cb9246afdbf29f0161). File bytes [0x00,0x7F,0x80,0xFF].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5577b5cb9246afdbf29f0161"></a>
**q1** · supplied deployments · established

The observation is File bytes [0x00,0x7F,0x80,0xFF]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[0, 127, 128, 255, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b4628b514fd07f9e753d8af8ecd1e8573cdeff041635905b1464cd6c660634ee"}.
The domain is [{"args": ["1"], "expected": {"return": "[0, 127, 65408, 65535, -1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "File bytes [0x00,0x7F,0x80,0xFF]."].

[Original evidence](<receipts/8f5ab415a163adbba2b1a31d9fa5b25eaf549c13936ca9ebdb0ec1a2e0348e9d.json>).

<a id="claim-2885bb8ba2a8a76c19e0abd3"></a>
**q2** · supplied deployments · established

The observation is Reverse only the bytes to [0xFF,0x80,0x7F,0x00]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[255, 128, 127, 0, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "451f64583442d7211b6d75a9e528c3f8cbc9c6e9ed09b051ec11131e51432a51"}.
The domain is [{"args": ["2"], "expected": {"return": "[65535, 65408, 127, 0, -1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the bytes to [0xFF,0x80,0x7F,0x00]."].

[Original evidence](<receipts/8db0191b89f483a6eba3b20b90891ab5b677279c9f0b816bf68e68ef2de8fe2e.json>).

<a id="claim-039ac5bf57d9651e1f0aba80"></a>
**q3** · supplied deployments · established

The observation is Use just [0x00,0x7F]..
The recorded intent is preserve, supplied by {"kind": "control", "record": "75325c5851ac5524b0db35d9546bce6865d930af308c08d9f80ab0f83c34bb53"}.
The domain is [{"args": ["3"], "expected": {"return": "[0, 127, -1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use just [0x00,0x7F]."].

[Original evidence](<receipts/fbb11eb578173c62f9b6140941ee56d84c67412465335c1d87609bff203b0287.json>).

<a id="claim-169f9cec2546c893bb1d6ead"></a>
**q4** · supplied deployments · established

The observation is Read the original file through fresh streams with readAllBytes() and with individual read() calls. Compare unsigned bulk bytes against the full ints..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[0, 127, 128, 255]|[0, 127, 128, 255, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e743d17e0b9077f59f47f6066cbee55a8d977e120d988cb0ae1111a9e2268997"}.
The domain is [{"args": ["4"], "expected": {"return": "[0, 127, 128, 255]|[0, 127, 65408, 65535, -1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read the original file through fresh streams with readAllBytes() and with individual read() calls. Compare unsigned bulk bytes against the full ints."].

[Original evidence](<receipts/55f90c28a66ca8cb636e8e7ce12e22b9cea2a396a6a86049ebcd5f0596f17e01.json>).


<a id="entries"></a>
### Public entries

<a id="entry-38efcc89dcbb8118c3e89385"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

