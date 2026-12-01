## Preservation review

- Registered checks [4 established](#claim-22ba6ac2884c0f7f195c6203).
- Control checks [1 established](#claim-37b996f92623f36961f8522f).
- Allowed differences [q1](#claim-22ba6ac2884c0f7f195c6203), [q2](#claim-50541ed9e4c2f13de3b77db9), [q4](#claim-2df01197ae802ed28e11a134), [q5](#claim-e1586a1f0a7d006ff27595e9).
  [q1](#claim-22ba6ac2884c0f7f195c6203) applies {"allowedChanges": [{"expectedNew": {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3309979f749dac7f50caee494f34dfd3cf228eed99a511935d407b0350b82c35"}.
  [q2](#claim-50541ed9e4c2f13de3b77db9) applies {"allowedChanges": [{"expectedNew": {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"one\"]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b3603e4c1e988023ff4f510ca8ba08e8b50385cb13ed682e73a5ad4202b58741"}.
  [q4](#claim-2df01197ae802ed28e11a134) applies {"allowedChanges": [{"expectedNew": {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]|true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d823c634f690384ea3a038d39d67f7bf6a1f048df478b470f479c31edb4a3f55"}.
  [q5](#claim-e1586a1f0a7d006ff27595e9) applies {"allowedChanges": [{"expectedNew": {"return": "ctx.Amount=\"1\" ctx.login=\"joe\""}, "input": 0}]}. Source {"kind": "selected claim", "record": "8dd9d49c2563dd6b66c26842cd09da2a61ff2f84c8f66954f08acc381fa4def6"}.
- Established [q1](#claim-22ba6ac2884c0f7f195c6203). Messages [A,B].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-22ba6ac2884c0f7f195c6203"></a>
**q1** · supplied deployments · established

The observation is Messages [A,B]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3309979f749dac7f50caee494f34dfd3cf228eed99a511935d407b0350b82c35"}.
The domain is [{"args": ["1"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Messages [A,B]."].

[Original evidence](<receipts/37d821101370b6e37944e9429cbeec8df1e7b273b34ebc00f6d25e4361395162.json>).

<a id="claim-50541ed9e4c2f13de3b77db9"></a>
**q2** · supplied deployments · established

The observation is Reverse only the message order to [B,A]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"one\"]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b3603e4c1e988023ff4f510ca8ba08e8b50385cb13ed682e73a5ad4202b58741"}.
The domain is [{"args": ["2"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the message order to [B,A]."].

[Original evidence](<receipts/08d04b49d67a90eb89d1e17205b1574f181872cad26d2a7cedce88fa61e1435f.json>).

<a id="claim-37b996f92623f36961f8522f"></a>
**q3** · supplied deployments · established

The observation is Use A alone..
The recorded intent is preserve, supplied by {"kind": "control", "record": "fb897fdbbad038fed99260283ccde79ab57dea7c419556170ed6f064a54201c5"}.
The domain is [{"args": ["3"], "expected": {"return": "[Transfer@32473 A=\"x\" Key=\"one\"]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use A alone."].

[Original evidence](<receipts/6ccfe3fd6e2bfa82b98ab985d10c2f138cc801cf9d0f5019647c8e96f01e4347.json>).

<a id="claim-2df01197ae802ed28e11a134"></a>
**q4** · supplied deployments · established

The observation is On the original history use explicit ID Transfer@32473 for both messages. Read both input maps again after formatting..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]|true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d823c634f690384ea3a038d39d67f7bf6a1f048df478b470f479c31edb4a3f55"}.
The domain is [{"args": ["4"], "expected": {"return": "UnsupportedOperationException|true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On the original history use explicit ID Transfer@32473 for both messages. Read both input maps again after formatting."].

[Original evidence](<receipts/9190c8a599ce4479a286431b717ce08ecb1035ffea1074da26f4bb4e701357bd.json>).

<a id="claim-e1586a1f0a7d006ff27595e9"></a>
**q5** · supplied deployments · established

The observation is Put login=joe into event context data, use message ID mdc with Amount=1, and set mdcPrefix="ctx." and eventPrefix="evt."..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "ctx.Amount=\"1\" ctx.login=\"joe\""}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8dd9d49c2563dd6b66c26842cd09da2a61ff2f84c8f66954f08acc381fa4def6"}.
The domain is [{"args": ["5"], "expected": {"return": "NullPointerException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put login=joe into event context data, use message ID mdc with Amount=1, and set mdcPrefix=\"ctx.\" and eventPrefix=\"evt.\"."].

[Original evidence](<receipts/37ff3e08fb11ae12a8801a5c103292d70f67489a17338b03f8768cb856d78148.json>).


<a id="entries"></a>
### Public entries

<a id="entry-88004a59426abfece7fb49b5"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

