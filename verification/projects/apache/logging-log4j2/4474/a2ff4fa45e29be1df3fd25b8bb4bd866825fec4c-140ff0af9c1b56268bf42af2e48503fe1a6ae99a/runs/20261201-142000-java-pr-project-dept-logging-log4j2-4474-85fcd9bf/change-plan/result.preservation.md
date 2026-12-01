## Preservation review

- Registered checks [3 established](#claim-fa8036ba4ca43be2d5c29029).
- Control checks [1 established](#claim-9359c42c2e71f0edd6ce3ff5).
- Allowed differences [q1](#claim-fa8036ba4ca43be2d5c29029), [q2](#claim-24f21d535247b784cb14eac7), [q4](#claim-668264aed2866cec95adff63).
  [q1](#claim-fa8036ba4ca43be2d5c29029) applies {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "875e2df18339b7dd3019c085929695c2a3eb4c2fe13881bc58ad77a41cf3b069"}.
  [q2](#claim-24f21d535247b784cb14eac7) applies {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "58723bb5793e43af9d7bd6af0b73a683fe6797f65dff30efc5a2600bdf987b23"}.
  [q4](#claim-668264aed2866cec95adff63) applies {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ead7a0c8d79dc9d81c82850c5b13d675e7f7830030e7a8be116bdfa57da90096"}.
- Established [q1](#claim-fa8036ba4ca43be2d5c29029). Null key
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fa8036ba4ca43be2d5c29029"></a>
**q1** · supplied deployments · established

The observation is Null key.
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "875e2df18339b7dd3019c085929695c2a3eb4c2fe13881bc58ad77a41cf3b069"}.
The domain is [{"args": ["1"], "expected": {"return": "null|v"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Null key"].

[Original evidence](<receipts/084708f200b5e6e4c33f11b3db8c8a7ba7cab3b0e8cdc448259cd619d6591a82.json>).

<a id="claim-24f21d535247b784cb14eac7"></a>
**q2** · supplied deployments · established

The observation is Change only the key to the empty string..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "58723bb5793e43af9d7bd6af0b73a683fe6797f65dff30efc5a2600bdf987b23"}.
The domain is [{"args": ["2"], "expected": {"return": "|v"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the key to the empty string."].

[Original evidence](<receipts/ecef6848c8d7608e749616a556cf78f1a41fe2982bd51ca2b443b12d75e718aa.json>).

<a id="claim-9359c42c2e71f0edd6ce3ff5"></a>
**q3** · supplied deployments · established

The observation is A one-space key and null value.
The recorded intent is preserve, supplied by {"kind": "control", "record": "9e11e67e117cee3ceab02bd102cf7e352184b4ba895455e2ded6a343b44a76c2"}.
The domain is [{"args": ["3"], "expected": {"return": " |null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "A one-space key and null value"].

[Original evidence](<receipts/f129bdd3845eab599e2067f2e01b5a60dd315c9360817b274fff127282145178.json>).

<a id="claim-668264aed2866cec95adff63"></a>
**q4** · supplied deployments · established

The observation is Pass the original null key and "v" to ConfigurationBuilderFactory.newConfigurationBuilder().newKeyValuePair..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "IllegalArgumentException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ead7a0c8d79dc9d81c82850c5b13d675e7f7830030e7a8be116bdfa57da90096"}.
The domain is [{"args": ["4"], "expected": {"return": "component"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass the original null key and \"v\" to ConfigurationBuilderFactory.newConfigurationBuilder().newKeyValuePair."].

[Original evidence](<receipts/c987bd2bb5eb26e67a4ed5231396c827f99688058cd866b79bebd2da051b7490.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2ac2676ea941ee69c8fe441d"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

