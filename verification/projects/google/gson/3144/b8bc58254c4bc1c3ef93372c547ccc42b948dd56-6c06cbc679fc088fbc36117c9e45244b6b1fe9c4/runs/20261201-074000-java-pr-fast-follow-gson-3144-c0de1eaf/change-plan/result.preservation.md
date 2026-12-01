## Preservation review

- Registered checks [3 established](#claim-8f286902eaa8f57b529ed1f3).
- Control checks [1 established](#claim-b9ee228372629e1fc10adeb7).
- Allowed differences [q1](#claim-8f286902eaa8f57b529ed1f3), [q4](#claim-4c98c12c2cad521af50e57be).
  [q1](#claim-8f286902eaa8f57b529ed1f3) applies {"allowedChanges": [{"expectedNew": {"return": "false:null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c9c6a132d304567a06996bf9713e1dddc3aaf5f32397f7455ca6a8fb5edffb52"}.
  [q4](#claim-4c98c12c2cad521af50e57be) applies {"allowedChanges": [{"expectedNew": {"return": "JsonSyntaxException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "32be5e7c5f054fc8df3f8670977804cffb3c3df3a942e18d4f56f90d2557c8ec"}.
- Established [q1](#claim-8f286902eaa8f57b529ed1f3). Deserialize the JSON string "null" (including the JSON quotation marks).
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-8f286902eaa8f57b529ed1f3"></a>
**q1** · supplied deployments · established

The observation is Deserialize the JSON string "null" (including the JSON quotation marks)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "false:null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c9c6a132d304567a06996bf9713e1dddc3aaf5f32397f7455ca6a8fb5edffb52"}.
The domain is [{"args": ["1"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Deserialize the JSON string \"null\" (including the JSON quotation marks)."].

[Original evidence](<receipts/a720db9f27ae9121e83d547fb7008ce303cd23f4fa0919c1c979a83fd4a3f15c.json>).

<a id="claim-191586815e1d5d3d23d9bf84"></a>
**q2** · supplied deployments · established

The observation is Change only JSON token kind from that string to bare null..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "f6ec0d8a5b5cc33cc0f9d3f1438aeeea2a2215398a83c53b9fa90bb3e57c81ce"}.
The domain is [{"args": ["2"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only JSON token kind from that string to bare null."].

[Original evidence](<receipts/245030ef2aac3ba4831a479647b4154d62e48af6088343d29031aec43227fe36.json>).

<a id="claim-b9ee228372629e1fc10adeb7"></a>
**q3** · supplied deployments · established

The observation is Deserialize the JSON string "other" as URI..
The recorded intent is preserve, supplied by {"kind": "control", "record": "034201cceb91c4e719f0fe95a3a1ecd89ee48bfde52b280b84593f55e0af57cc"}.
The domain is [{"args": ["3"], "expected": {"return": "false:other"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Deserialize the JSON string \"other\" as URI."].

[Original evidence](<receipts/604420955bb28b096c4242811d6511b9497a6379e1e9d937e86f0616a02ba230.json>).

<a id="claim-4c98c12c2cad521af50e57be"></a>
**q4** · supplied deployments · established

The observation is Keep the JSON string "null" but select URL.class, which requires an absolute URL with a protocol..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "JsonSyntaxException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "32be5e7c5f054fc8df3f8670977804cffb3c3df3a942e18d4f56f90d2557c8ec"}.
The domain is [{"args": ["4"], "expected": {"return": "absent"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep the JSON string \"null\" but select URL.class, which requires an absolute URL with a protocol."].

[Original evidence](<receipts/17479d5e637c31a32b241510630651a7b8734b623da469d668078a3b4b963fae.json>).


<a id="entries"></a>
### Public entries

<a id="entry-ed38677204fe122ea0616bd2"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

