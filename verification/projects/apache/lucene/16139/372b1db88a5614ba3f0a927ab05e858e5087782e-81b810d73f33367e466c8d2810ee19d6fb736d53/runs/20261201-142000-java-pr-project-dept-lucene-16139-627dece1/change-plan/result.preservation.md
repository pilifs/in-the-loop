## Preservation review

- Registered checks [4 established](#claim-d697ce6fefea586c91ac04be).
- Control checks [1 established](#claim-e44d3dbc76ff0c9617390369).
- Allowed differences [q1](#claim-d697ce6fefea586c91ac04be), [q4](#claim-f7fa0e4a3c15608c1944c453), [q5](#claim-47af058b41305e13635ae56a).
  [q1](#claim-d697ce6fefea586c91ac04be) applies {"allowedChanges": [{"expectedNew": {"return": "0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1a69a0648384f500d37e6cfaadfc329c0474088dc9619cf40d51508b686f784c"}.
  [q4](#claim-f7fa0e4a3c15608c1944c453) applies {"allowedChanges": [{"expectedNew": {"return": "0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ea998dba4ca833c77370c604ccdff6cf1ffbc57674368644722f0e38e27dacc9"}.
  [q5](#claim-47af058b41305e13635ae56a) applies {"allowedChanges": [{"expectedNew": {"return": "0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5f74d74ab5b1f23560d0fcb713b57bef07873cde5ffbe7b67e6b6eeb7c1aa876"}.
- Established [q1](#claim-d697ce6fefea586c91ac04be). tfn = 1e−30, lambda = 0.25.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-d697ce6fefea586c91ac04be"></a>
**q1** · supplied deployments · established

The observation is tfn = 1e−30, lambda = 0.25..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1a69a0648384f500d37e6cfaadfc329c0474088dc9619cf40d51508b686f784c"}.
The domain is [{"args": ["1"], "expected": {"return": "8000000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "tfn = 1e−30, lambda = 0.25."].

[Original evidence](<receipts/2738530f30b341fccd562bda0baef3e54dd9c3256a04ae0eacd0be50bf82f5e2.json>).

<a id="claim-ca58ebc87ac8c5ce7ef1275e"></a>
**q2** · supplied deployments · established

The observation is Change only tfn from 1e−30 to 1..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8959601e4e834273250000859663f15cd35a300a0b92bf42b789feeb67e0e7d8"}.
The domain is [{"args": ["2"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only tfn from 1e−30 to 1."].

[Original evidence](<receipts/54fa67a627b2d9f97330fad801578a2261f8ad35cf961f7171829e232af7c965.json>).

<a id="claim-e44d3dbc76ff0c9617390369"></a>
**q3** · supplied deployments · established

The observation is Use tfn=1 and lambda=4..
The recorded intent is preserve, supplied by {"kind": "control", "record": "da6d63ca1f8ec4bc000c7f356241905a06548f7c389b4ca8c13471b8b474aa5c"}.
The domain is [{"args": ["3"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use tfn=1 and lambda=4."].

[Original evidence](<receipts/34b2e9015bcd75c5dfdc819509c054c8aab0c1bc17e16f69cd7b00dcf1ff9c00.json>).

<a id="claim-f7fa0e4a3c15608c1944c453"></a>
**q4** · supplied deployments · established

The observation is Change only the supplied BasicStats field, boost and corpus counts as a group, keeping the intent tfn and lambda..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ea998dba4ca833c77370c604ccdff6cf1ffbc57674368644722f0e38e27dacc9"}.
The domain is [{"args": ["4"], "expected": {"return": "8000000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the supplied BasicStats field, boost and corpus counts as a group, keeping the intent tfn and lambda."].

[Original evidence](<receipts/e75c505bca153928272003a608e265711b87e192d651f15c08a8df3696b3ab2a.json>).

<a id="claim-47af058b41305e13635ae56a"></a>
**q5** · supplied deployments · established

The observation is tfn=1 and lambda=Math.nextUp(1.0)..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5f74d74ab5b1f23560d0fcb713b57bef07873cde5ffbe7b67e6b6eeb7c1aa876"}.
The domain is [{"args": ["5"], "expected": {"return": "8000000000000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "tfn=1 and lambda=Math.nextUp(1.0)."].

[Original evidence](<receipts/df18f6c3f0a124d7c930e0c9a68895e50658e7a0bdc81899e88291fcc1439501.json>).


<a id="entries"></a>
### Public entries

<a id="entry-46b3737389cd150c2da2c308"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

