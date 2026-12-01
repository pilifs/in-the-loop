## Preservation review

- Registered checks [1 blocked, 2 established](#claim-5b086e8e03ce6e4b26b03955).
- Control checks [1 established](#claim-0fd8eabc8b86d84862f03e7a).
- Allowed differences [q1](#claim-5b086e8e03ce6e4b26b03955), [q4](#claim-e51f42624666930dc1caa875).
  [q1](#claim-5b086e8e03ce6e4b26b03955) applies {"allowedChanges": [{"expectedNew": {"return": "'green'|true|none,raw"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2c571b3ca93da7e2ebc0c7f8bdfab73e1b2280a5713c4ab49753bd69fa498292"}.
  [q4](#claim-e51f42624666930dc1caa875) applies {"allowedChanges": [{"expectedNew": {"return": "{'green':'green'}|true|raw,raw"}, "input": 0}]}. Source {"kind": "selected claim", "record": "be8b9d35e52e814cb925c7c40d9e2373584b73630a6dcf4061c3b040ae0948bb"}.
- Established [q1](#claim-5b086e8e03ce6e4b26b03955). Write the recording value once, then close the generator.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5b086e8e03ce6e4b26b03955"></a>
**q1** · supplied deployments · established

The observation is Write the recording value once, then close the generator..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "'green'|true|none,raw"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2c571b3ca93da7e2ebc0c7f8bdfab73e1b2280a5713c4ab49753bd69fa498292"}.
The domain is [{"args": ["1"], "expected": {"return": "'green'|true|none,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Write the recording value once, then close the generator."].

[Original evidence](<receipts/3d2a81fd5ce1e594e08a7b571033254f9ab53bf33c3bb0da04b33274ddd7cf04.json>).

<a id="claim-959104dd90a921610c1148fc"></a>
**q2** · supplied deployments · established

The observation is Change only the factory delimiter to the ordinary double quote..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "fb52c53f471776c76313a616088ac5e0567f6af2a488d10d71333617897c383b"}.
The domain is [{"args": ["2"], "expected": {"return": "\"green\"|true|none,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the factory delimiter to the ordinary double quote."].

[Original evidence](<receipts/2473db8499a392810e950302a1df09f749ad60e6292e9a7ca028f9f4ba619781.json>).

<a id="claim-0fd8eabc8b86d84862f03e7a"></a>
**q3** · supplied deployments · established

The observation is Keep the custom delimiter and write the ordinary Java String overload without the recording wrapper..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9bedda1926167d1b3d6c95a16db352754805feab97002d56364b50ec78c4f06d"}.
The domain is [{"args": ["3"], "expected": {"return": "'green'|true|none,none"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the custom delimiter and write the ordinary Java String overload without the recording wrapper."].

[Original evidence](<receipts/8dac42ebe78d571506046b26baa1f5cd99cb064a4e80b56b0cff77bab3e01bee.json>).

<a id="claim-e51f42624666930dc1caa875"></a>
**q4** · supplied deployments · blocked

The observation is Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "{'green':'green'}|true|raw,raw"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "be8b9d35e52e814cb925c7c40d9e2373584b73630a6dcf4061c3b040ae0948bb"}.
The domain is [{"args": ["4"], "expected": {"return": "{'green':'green'}|true|quoted,quoted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8."].
First missing evidence: 0.

[Original evidence](<receipts/9dcac204f687ab99608bdfde4142a0ed69da59f35207fc290c8a5af5b0b98f2c.json>).


<a id="entries"></a>
### Public entries

<a id="entry-5a47a7c32c7f26433a6119af"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

