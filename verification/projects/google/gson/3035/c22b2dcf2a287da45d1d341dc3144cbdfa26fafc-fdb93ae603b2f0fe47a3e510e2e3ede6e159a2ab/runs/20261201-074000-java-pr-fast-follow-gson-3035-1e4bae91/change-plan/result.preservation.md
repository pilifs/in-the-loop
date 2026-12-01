## Preservation review

- Registered checks [4 established](#claim-0e4fb368e86f3dec9d56484d).
- Control checks [1 established](#claim-3bec7150b00b9ea83f27ea5c).
- Allowed differences [q1](#claim-0e4fb368e86f3dec9d56484d), [q4](#claim-0fb14294cc8a3222653770a2).
  [q1](#claim-0e4fb368e86f3dec9d56484d) applies {"allowedChanges": [{"expectedNew": {"return": "true,true,1E+400"}, "input": 0}]}. Source {"kind": "selected claim", "record": "f8c043c9f2f4df9919997a4f1640999d7b05117dad002a162e8631d1876ad011"}.
  [q4](#claim-0fb14294cc8a3222653770a2) applies {"allowedChanges": [{"expectedNew": {"return": "true,true,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "73abe752ca4d290695e70d07e1b8a98dcad2dcde43c99526ba6cb0015c675d53"}.
- Established [q1](#claim-0e4fb368e86f3dec9d56484d). Pass `new BigDecimal("1E400")` to the adapter.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-0e4fb368e86f3dec9d56484d"></a>
**q1** · supplied deployments · established

The observation is Pass `new BigDecimal("1E400")` to the adapter..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,true,1E+400"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "f8c043c9f2f4df9919997a4f1640999d7b05117dad002a162e8631d1876ad011"}.
The domain is [{"args": ["1"], "expected": {"return": "rejected"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass `new BigDecimal(\"1E400\")` to the adapter."].

[Original evidence](<receipts/4d795f185ca25a17e07a3fe5ed75feeac9d773d9ccc0c5187df2528999bc006e.json>).

<a id="claim-d6028d6c69f15e386baf4043"></a>
**q2** · supplied deployments · established

The observation is Change only the exponent from 400 to 308..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "89269c60a666eefb1cfbb73381c4d3a9ebd63168516776fae32e0d255c5d14ca"}.
The domain is [{"args": ["2"], "expected": {"return": "true,true,1E+308"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the exponent from 400 to 308."].

[Original evidence](<receipts/5a44ae2f0af5af9c490005ad83ef84553cf3cab38bcee32cb830c99bdd4cf163.json>).

<a id="claim-3bec7150b00b9ea83f27ea5c"></a>
**q3** · supplied deployments · established

The observation is Supply Double.POSITIVE_INFINITY in STRICT mode..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4bb2533979f28b6d058da286a37f67860f6ed7c9b4300972ee85c76bc1c09972"}.
The domain is [{"args": ["3"], "expected": {"return": "rejected"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply Double.POSITIVE_INFINITY in STRICT mode."].

[Original evidence](<receipts/87e5369fff8e93b9565e54f96a362d7216bca60237e96d0c7d762868a6e0c447.json>).

<a id="claim-0fb14294cc8a3222653770a2"></a>
**q4** · supplied deployments · established

The observation is Use BigInteger.TEN.pow(400). Write it through both the tree and text APIs and parse the resulting numbers as BigInteger..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,true,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "73abe752ca4d290695e70d07e1b8a98dcad2dcde43c99526ba6cb0015c675d53"}.
The domain is [{"args": ["4"], "expected": {"return": "rejected,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use BigInteger.TEN.pow(400). Write it through both the tree and text APIs and parse the resulting numbers as BigInteger."].

[Original evidence](<receipts/01f6a9a185f9d6e2d679640d66ed93b462a86faf4c27952c6fdfb7700ce3fdc4.json>).

<a id="claim-b429ee8ea5fa2c59c5a7f765"></a>
**q5** · supplied deployments · established

The observation is Use a custom Number with mathematical value 10⁴⁰⁰, `toString()` returning `"1e400"`, and doubleValue returning positive infinity. Compare strict text and tree writes..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "1e84b088532f7e2a1a2bc399b5601a5e638e592dadd806e99aa7f11dc587c9e3"}.
The domain is [{"args": ["5"], "expected": {"return": "rejected,true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use a custom Number with mathematical value 10⁴⁰⁰, `toString()` returning `\"1e400\"`, and doubleValue returning positive infinity. Compare strict text and tree writes."].

[Original evidence](<receipts/656aa2e31083d307ff1ed590f02f8d569f02a550c6e1637897938620302ee8ec.json>).


<a id="entries"></a>
### Public entries

<a id="entry-035487cae29cc567e57e9158"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

