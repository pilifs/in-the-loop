## Preservation review

- Registered checks [2 blocked, 1 established](#claim-24ac941dd901377f293bea2b).
- Control checks [1 established](#claim-09a85c2fa309928d0e9b28d3).
- Allowed differences [q1](#claim-24ac941dd901377f293bea2b), [q4](#claim-adb4d49e31174e3fa11fa2ca).
  [q1](#claim-24ac941dd901377f293bea2b) applies {"allowedChanges": [{"expectedNew": {"return": "false:null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c9c6a132d304567a06996bf9713e1dddc3aaf5f32397f7455ca6a8fb5edffb52"}.
  [q4](#claim-adb4d49e31174e3fa11fa2ca) applies {"allowedChanges": [{"expectedNew": {"return": "JsonSyntaxException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "32be5e7c5f054fc8df3f8670977804cffb3c3df3a942e18d4f56f90d2557c8ec"}.
- Established [q4](#claim-adb4d49e31174e3fa11fa2ca). Keep the JSON string "null" but select URL.class, which requires an absolute URL with a protocol.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-24ac941dd901377f293bea2b"></a>
**q1** · supplied deployments · blocked

The observation is Deserialize the JSON string "null" (including the JSON quotation marks)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false:null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c9c6a132d304567a06996bf9713e1dddc3aaf5f32397f7455ca6a8fb5edffb52"}.
The domain is [{"args": ["1"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Deserialize the JSON string \"null\" (including the JSON quotation marks)."].
First missing evidence: 0.

[Original evidence](<receipts/69600be7d2359c46b68cbd6a79150c97178669455fc6987a8747ad4d61caafd2.json>).

<a id="claim-1405a5cbc026cdbb6032838c"></a>
**q2** · supplied deployments · blocked

The observation is Change only JSON token kind from that string to bare null..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f6ec0d8a5b5cc33cc0f9d3f1438aeeea2a2215398a83c53b9fa90bb3e57c81ce"}.
The domain is [{"args": ["2"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only JSON token kind from that string to bare null."].
First missing evidence: 0.

[Original evidence](<receipts/c8c2521062a9c919cc82eb4ebf998a9b1a621d74010a87523f6c95c313e05f8b.json>).

<a id="claim-09a85c2fa309928d0e9b28d3"></a>
**q3** · supplied deployments · established

The observation is Deserialize the JSON string "other" as URI..
The recorded intent is preserve, supplied by {"kind": "control", "record": "034201cceb91c4e719f0fe95a3a1ecd89ee48bfde52b280b84593f55e0af57cc"}.
The domain is [{"args": ["3"], "expected": {"return": "false:other"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Deserialize the JSON string \"other\" as URI."].

[Original evidence](<receipts/3388bf3dc52ebb4bb95cb81fae2c1dfe2d297f6b50223935981d6a9d2d2023ad.json>).

<a id="claim-adb4d49e31174e3fa11fa2ca"></a>
**q4** · supplied deployments · established

The observation is Keep the JSON string "null" but select URL.class, which requires an absolute URL with a protocol..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "JsonSyntaxException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "32be5e7c5f054fc8df3f8670977804cffb3c3df3a942e18d4f56f90d2557c8ec"}.
The domain is [{"args": ["4"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the JSON string \"null\" but select URL.class, which requires an absolute URL with a protocol."].

[Original evidence](<receipts/fa1de7f683e91d492dce9272c97af92d304589232fa39dc90172adb91a52540a.json>).


<a id="entries"></a>
### Public entries

<a id="entry-7aaec6a55ccea5f433eabe81"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

