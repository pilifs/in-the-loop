## Preservation review

- Registered checks [3 established](#claim-fb2be830b115647980c6286f).
- Control checks [1 established](#claim-25d68c748936f7cb0c651734).
- Allowed differences [q1](#claim-fb2be830b115647980c6286f), [q2](#claim-c2abad2d94709420a634c6ae), [q4](#claim-226537a7ccd84efd0b29b799).
  [q1](#claim-fb2be830b115647980c6286f) applies {"allowedChanges": [{"expectedNew": {"return": "[false, true]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "e950a9a0979b936ec5efa92ed2c446f58f9480311183ef85e24bf4b3a6bb3ea4"}.
  [q2](#claim-c2abad2d94709420a634c6ae) applies {"allowedChanges": [{"expectedNew": {"return": "[true, false]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "86767a6719b847c6345f80040755c08996814db46edf9d8b12df6a553e5928a2"}.
  [q4](#claim-226537a7ccd84efd0b29b799) applies {"allowedChanges": [{"expectedNew": {"return": "[TRACE, TRACE, INFO, INFO]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c33dddd63dc76658052dbe6464dd95384082828e84b1cceab8245cd468fda2d4"}.
- Established [q1](#claim-fb2be830b115647980c6286f). Set additivity false, then true through the mismatched registration key.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-fb2be830b115647980c6286f"></a>
**q1** · supplied deployments · established

The observation is Set additivity false, then true through the mismatched registration key..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[false, true]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "e950a9a0979b936ec5efa92ed2c446f58f9480311183ef85e24bf4b3a6bb3ea4"}.
The domain is [{"args": ["1"], "expected": {"return": "[true, true]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set additivity false, then true through the mismatched registration key."].

[Original evidence](<receipts/3f8363c42607fbd298986d2b7c13dfaf007e5bd612e6b250e443e572139e1a08.json>).

<a id="claim-c2abad2d94709420a634c6ae"></a>
**q2** · supplied deployments · established

The observation is Reverse only the setter order to true, then false..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[true, false]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "86767a6719b847c6345f80040755c08996814db46edf9d8b12df6a553e5928a2"}.
The domain is [{"args": ["2"], "expected": {"return": "[true, true]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the setter order to true, then false."].

[Original evidence](<receipts/15e61c5506104e8160f15d4b884f439c241a26d318a1a8c8bdf4bc42ca968fa5.json>).

<a id="claim-25d68c748936f7cb0c651734"></a>
**q3** · supplied deployments · established

The observation is Change the registered object's name to match its key, leaving the original false-then-true calls fixed..
The recorded intent is preserve, supplied by {"kind": "control", "record": "d4f2fed2469bd415be516d0946f832e1c4636314476959d8017a9f38689d4195"}.
The domain is [{"args": ["3"], "expected": {"return": "[false, true]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change the registered object's name to match its key, leaving the original false-then-true calls fixed."].

[Original evidence](<receipts/51bd9a57db09de400422ad95f7e2d21779df430512fb1e93a46d545f0d83e9f3.json>).

<a id="claim-226537a7ccd84efd0b29b799"></a>
**q4** · supplied deployments · established

The observation is In the caller-classloader LoggerContext configure four exact names at INFO: com.foo, com.foo.child, com.foobar and com.foobar.child. Call Configurator.setAllLevels("com.foo", TRACE), then read Logger.getLevel() in that stated order..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[TRACE, TRACE, INFO, INFO]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c33dddd63dc76658052dbe6464dd95384082828e84b1cceab8245cd468fda2d4"}.
The domain is [{"args": ["4"], "expected": {"return": "[TRACE, TRACE, TRACE, TRACE]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In the caller-classloader LoggerContext configure four exact names at INFO: com.foo, com.foo.child, com.foobar and com.foobar.child. Call Configurator.setAllLevels(\"com.foo\", TRACE), then read Logger.getLevel() in that stated order."].

[Original evidence](<receipts/ee5015e693ab0d5aa1dc84d750de9a6c3f9aa41d7b6fa217d92e9dd16dd02bdf.json>).


<a id="entries"></a>
### Public entries

<a id="entry-14c7defd6f7cfd5eb4afcbb5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

