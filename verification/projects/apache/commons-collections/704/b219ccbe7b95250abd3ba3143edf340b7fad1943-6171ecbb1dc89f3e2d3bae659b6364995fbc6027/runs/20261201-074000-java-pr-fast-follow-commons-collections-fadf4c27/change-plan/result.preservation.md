## Preservation review

- Registered checks [3 blocked](#claim-7c168f6a67f50a4406711d0d).
- Control checks [1 blocked](#claim-40a8602ba56fef2185ac1e9a).
- Allowed differences [q1](#claim-7c168f6a67f50a4406711d0d), [q2](#claim-48bf793ecec1a93800815dfb), [q4](#claim-3ca7bb0106119614477d6720).
  [q1](#claim-7c168f6a67f50a4406711d0d) applies {"allowedChanges": [{"expectedNew": {"return": "1000,[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "709a35044e85e40eceb9b0745fcb9ce945b1de1f6f82772a12122d0b42a92afd"}.
  [q2](#claim-48bf793ecec1a93800815dfb) applies {"allowedChanges": [{"expectedNew": {"return": "-1000,[]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "838a4a98e3ca889e9c5ab783eefc421ff5c85de561a42cc4f7e3a584b03df826"}.
  [q4](#claim-3ca7bb0106119614477d6720) applies {"allowedChanges": [{"expectedNew": {"return": "2147483647,[k]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "c8eea4ed7f959e1ab1eb9ba47835c9db79f7b0c10206d66a1c9eb81d9bfd28e2"}.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-7c168f6a67f50a4406711d0d"></a>
**q1** · supplied deployments · blocked

The observation is Use one mapping k → 1000..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1000,[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "709a35044e85e40eceb9b0745fcb9ce945b1de1f6f82772a12122d0b42a92afd"}.
The domain is [{"args": ["1"], "expected": {"return": "-24,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use one mapping k → 1000."].
First missing evidence: 0.

[Original evidence](<receipts/8c6250612533a39cf021e1d5d14a3f1bb3d784c11565c776761d8736a11651bf.json>).

<a id="claim-48bf793ecec1a93800815dfb"></a>
**q2** · supplied deployments · blocked

The observation is Change only the map value to −1000..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "-1000,[]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "838a4a98e3ca889e9c5ab783eefc421ff5c85de561a42cc4f7e3a584b03df826"}.
The domain is [{"args": ["2"], "expected": {"return": "24,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the map value to −1000."].
First missing evidence: 0.

[Original evidence](<receipts/f93be4a747d84980cfcb61ff805b4fad495db0babd8a0c5f5ecc682ae9d71cb9.json>).

<a id="claim-40a8602ba56fef2185ac1e9a"></a>
**q3** · supplied deployments · blocked

The observation is Use 127 as the map value..
The recorded intent is preserve, supplied by {"kind": "control", "record": "2cf5fad04ff0f525a9c4700ac1798446afc87762d0343baad4a93788347a9f96"}.
The domain is [{"args": ["3"], "expected": {"return": "127,[]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use 127 as the map value."].
First missing evidence: 0.

[Original evidence](<receipts/9a3cb8d621d978cfbbbaadad89f339debf32078e17890b71295a9d15a532a5b4.json>).

<a id="claim-3ca7bb0106119614477d6720"></a>
**q4** · supplied deployments · blocked

The observation is Remove the entry. Retain the recording function returning Integer.MAX_VALUE..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2147483647,[k]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "c8eea4ed7f959e1ab1eb9ba47835c9db79f7b0c10206d66a1c9eb81d9bfd28e2"}.
The domain is [{"args": ["4"], "expected": {"return": "-1,[k]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove the entry. Retain the recording function returning Integer.MAX_VALUE."].
First missing evidence: 0.

[Original evidence](<receipts/be7d4b9da0b9a76d7877fcc12a4643ecf309152508d25f80e319b90c975b80ad.json>).


<a id="entries"></a>
### Public entries

<a id="entry-de1cff131ca8f11b3e3b6d52"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

