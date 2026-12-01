## Preservation review

- Registered checks [4 established](#claim-033acb766a9994bab51671ee).
- Control checks [1 established](#claim-64e3c409a8dd824e9ce09c49).
- Allowed differences [q1](#claim-033acb766a9994bab51671ee), [q2](#claim-6a61890fa25d2339ad40e5cc), [q4](#claim-9ff5430965dd68c1bc0a41a1).
  [q1](#claim-033acb766a9994bab51671ee) applies {"allowedChanges": [{"expectedNew": {"return": "true|0|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d599b922072d44c642c00205ee2e6cec185d91b90e49da5806a72310969f5c3b"}.
  [q2](#claim-6a61890fa25d2339ad40e5cc) applies {"allowedChanges": [{"expectedNew": {"return": "true|0|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "0136669b26f88891a221e947185a967e30df42c88ee6889c7cf7107d82e7304e"}.
  [q4](#claim-9ff5430965dd68c1bc0a41a1) applies {"allowedChanges": [{"expectedNew": {"return": "null|1.0|0.5|InvalidMediaTypeException"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ea1e8b61ec8a9034ead92e13d5de7a425192fd607869a64caa6b68b3fff13fa1"}.
- Established [q1](#claim-033acb766a9994bab51671ee). Compare A to B.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-033acb766a9994bab51671ee"></a>
**q1** · supplied deployments · established

The observation is Compare A to B..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|0|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d599b922072d44c642c00205ee2e6cec185d91b90e49da5806a72310969f5c3b"}.
The domain is [{"args": ["1"], "expected": {"return": "false|-1|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compare A to B."].

[Original evidence](<receipts/4ba3ae2de0c364413a1831ce9cd008dd956de6bad3203dd1472e73ff1a7c7fa1.json>).

<a id="claim-6a61890fa25d2339ad40e5cc"></a>
**q2** · supplied deployments · established

The observation is Reverse only the direction and compare B to A..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|0|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "0136669b26f88891a221e947185a967e30df42c88ee6889c7cf7107d82e7304e"}.
The domain is [{"args": ["2"], "expected": {"return": "true|0|false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the direction and compare B to A."].

[Original evidence](<receipts/65d4888fb3a389591c2b61d5b22036dae6bf303f09a7868bbcb8cbb1358b4a72.json>).

<a id="claim-64e3c409a8dd824e9ce09c49"></a>
**q3** · supplied deployments · established

The observation is Use ordinary parameter pairs text/plain;profile=A and text/plain;PROFILE=B..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4a9c30b442f1a81a8af57f4ad422b6e1a0783f8f7c22a308335fcc4c3f0d9ef8"}.
The domain is [{"args": ["3"], "expected": {"return": "false|-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use ordinary parameter pairs text/plain;profile=A and text/plain;PROFILE=B."].

[Original evidence](<receipts/9c068aa4a440ddcda92f5590c1f9f8426fe56c69788597d5587ab631197d830c.json>).

<a id="claim-9ff5430965dd68c1bc0a41a1"></a>
**q4** · supplied deployments · established

The observation is Parse MediaType text/plain;Q=0.5, call removeQualityValue, then inspect getParameter("q"), getQualityValue() and the original. Separately parse text/plain;Q=1.1..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "null|1.0|0.5|InvalidMediaTypeException"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ea1e8b61ec8a9034ead92e13d5de7a425192fd607869a64caa6b68b3fff13fa1"}.
The domain is [{"args": ["4"], "expected": {"return": "0.5|0.5|0.5|accepted"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse MediaType text/plain;Q=0.5, call removeQualityValue, then inspect getParameter(\"q\"), getQualityValue() and the original. Separately parse text/plain;Q=1.1."].

[Original evidence](<receipts/b7ebd831a9f03bceedfc145b332ffa36c7200c8f21366586e4b4e6fd59c02059.json>).

<a id="claim-a0d6bddaa07403cf8669079d"></a>
**q5** · supplied deployments · established

The observation is Construct new MediaType("text","plain",Map.of("q","0.1234")) and use toString as an outgoing Accept field value..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "44edeec54145b54bc51588fa09b70f776c3cd80000401ec3a24a2e55127ec10f"}.
The domain is [{"args": ["5"], "expected": {"return": "text/plain;q=0.1234"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Construct new MediaType(\"text\",\"plain\",Map.of(\"q\",\"0.1234\")) and use toString as an outgoing Accept field value."].

[Original evidence](<receipts/f4b24ebfa5771a7460d8ab0903dac90161601442e3468064809fc3243c89d704.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c06b1970868b5878018c7f71"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

