## Preservation review

- Registered checks [3 established](#claim-e8730b0e66411afb40948f73).
- Control checks [1 established](#claim-12c8e06088581f90248e2007).
- Allowed differences [q1](#claim-e8730b0e66411afb40948f73), [q2](#claim-bba5fa550d4366558480b6f7), [q3](#claim-12c8e06088581f90248e2007), [q4](#claim-1b46f0af0aafd1fd9122d1aa).
  [q1](#claim-e8730b0e66411afb40948f73) applies {"allowedChanges": [{"expectedNew": {"return": "true|3|[65, 65, 66]|[65, 65, 66]|[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "debc71c7c7ecbf253d5b5ef3c4310b080d8943de536617a217adc6cea28c57b3"}.
  [q2](#claim-bba5fa550d4366558480b6f7) applies {"allowedChanges": [{"expectedNew": {"return": "true|3|[66, 65, 65]|[66, 65, 65]|[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "766e14443d17d796f619d22e5f746abeaea7d1fed1ab45cad97573032e28be5d"}.
  [q3](#claim-12c8e06088581f90248e2007) applies {"allowedChanges": [{"expectedNew": {"return": "true|1|[65]|[65]|[]"}, "input": 0}]}. Source {"kind": "control", "record": "2c9cb3494ea86d12e3bf0226a995a9bb9dbf68b10be525a13abfb0b5c465da6b"}.
  [q4](#claim-1b46f0af0aafd1fd9122d1aa) applies {"allowedChanges": [{"expectedNew": {"return": "true|3|[65, 65, 66]|[65, 65, 66]|[65, 65, 66, -1]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d893897e5d67f082f8bcb9d96176eb50b54deefee0a836a8df56a20189dcc52d"}.
- Established [q1](#claim-e8730b0e66411afb40948f73). In order append two bytes 0x141, then one byte 0x142 via writeRepeat.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e8730b0e66411afb40948f73"></a>
**q1** · supplied deployments · established

The observation is In order append two bytes 0x141, then one byte 0x142 via writeRepeat..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|3|[65, 65, 66]|[65, 65, 66]|[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "debc71c7c7ecbf253d5b5ef3c4310b080d8943de536617a217adc6cea28c57b3"}.
The domain is [{"args": ["1"], "expected": {"return": "absent|3|[65, 65, 66]|[65, 65, 66]|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In order append two bytes 0x141, then one byte 0x142 via writeRepeat."].

[Original evidence](<receipts/b63337401df8d17053fd4d2080702dc80f95e7150b36ad85ced15f85bb7c59fe.json>).

<a id="claim-bba5fa550d4366558480b6f7"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order of the two append requests..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|3|[66, 65, 65]|[66, 65, 65]|[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "766e14443d17d796f619d22e5f746abeaea7d1fed1ab45cad97573032e28be5d"}.
The domain is [{"args": ["2"], "expected": {"return": "absent|3|[66, 65, 65]|[66, 65, 65]|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order of the two append requests."].

[Original evidence](<receipts/beb67165669e37b039aab93a6c998600a54cd6038ce6bbfb7cf6b1f9ac8ed97e.json>).

<a id="claim-12c8e06088581f90248e2007"></a>
**q3** · supplied deployments · established

The observation is After writing one 65 with write(int), add zero further copies of 66..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|1|[65]|[65]|[]"}, "input": 0}]}, supplied by {"kind": "control", "record": "2c9cb3494ea86d12e3bf0226a995a9bb9dbf68b10be525a13abfb0b5c465da6b"}.
The domain is [{"args": ["3"], "expected": {"return": "absent|1|[65]|[65]|[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "After writing one 65 with write(int), add zero further copies of 66."].

[Original evidence](<receipts/be496b7ca3654eaa197f2c156ab4d22427df6cc38b6aa18b72db141d4fd6e2a8.json>).

<a id="claim-1b46f0af0aafd1fd9122d1aa"></a>
**q4** · supplied deployments · established

The observation is Read the original accumulated sequence through the stream's public toInputStream and consume to EOF..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|3|[65, 65, 66]|[65, 65, 66]|[65, 65, 66, -1]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d893897e5d67f082f8bcb9d96176eb50b54deefee0a836a8df56a20189dcc52d"}.
The domain is [{"args": ["4"], "expected": {"return": "absent|3|[65, 65, 66]|[65, 65, 66]|[65, 65, 66, -1]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Read the original accumulated sequence through the stream's public toInputStream and consume to EOF."].

[Original evidence](<receipts/7699b8eb759757aa7c96dd16651ad3c91ed3ed63f84e54ddb85a8d0797f8180b.json>).


<a id="entries"></a>
### Public entries

<a id="entry-8a616aea6372da5e18385288"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

