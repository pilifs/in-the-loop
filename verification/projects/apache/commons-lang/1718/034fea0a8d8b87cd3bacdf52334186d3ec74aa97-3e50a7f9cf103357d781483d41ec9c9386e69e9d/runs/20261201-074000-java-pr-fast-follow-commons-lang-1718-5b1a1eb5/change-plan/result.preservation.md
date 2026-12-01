## Preservation review

- Registered checks [3 established](#claim-ed504fab92221fbb4640a92e).
- Control checks [1 established](#claim-f8fd98012268c048abd84950).
- Allowed differences [q1](#claim-ed504fab92221fbb4640a92e), [q2](#claim-f00b10e98cf93f2b2ea34bf0), [q4](#claim-429ff1a27a21c88ae8ad57a4).
  [q1](#claim-ed504fab92221fbb4640a92e) applies {"allowedChanges": [{"expectedNew": {"return": "2,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "1290a915c27f9452556935f19631ec69a34cfa416af6c6cefccb78e77f0c1c10"}.
  [q2](#claim-f00b10e98cf93f2b2ea34bf0) applies {"allowedChanges": [{"expectedNew": {"return": "3,true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "37f1d5f9f36cf5bf1f5f0b07e2947152bcce5b1caa9498520dd9f29ae72d9d9e"}.
  [q4](#claim-429ff1a27a21c88ae8ad57a4) applies {"allowedChanges": [{"expectedNew": {"return": "0,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "57d60d3c95cca40aa6adf535eabe0d3f228512126f0797960f6f198e5beba254"}.
- Established [q1](#claim-ed504fab92221fbb4640a92e). Use [NaN,4,NaN,9].
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-ed504fab92221fbb4640a92e"></a>
**q1** · supplied deployments · established

The observation is Use [NaN,4,NaN,9]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "2,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "1290a915c27f9452556935f19631ec69a34cfa416af6c6cefccb78e77f0c1c10"}.
The domain is [{"args": ["1"], "expected": {"return": "-1,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use [NaN,4,NaN,9]."].

[Original evidence](<receipts/608539fdc12bc218389aeb31983b626941dacb418e37777092a7deb5b5285abd.json>).

<a id="claim-f00b10e98cf93f2b2ea34bf0"></a>
**q2** · supplied deployments · established

The observation is Reverse only array order to [9,NaN,4,NaN]..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "3,true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "37f1d5f9f36cf5bf1f5f0b07e2947152bcce5b1caa9498520dd9f29ae72d9d9e"}.
The domain is [{"args": ["2"], "expected": {"return": "-1,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only array order to [9,NaN,4,NaN]."].

[Original evidence](<receipts/31c098a395732cc779b3f9948d4dd615821822051951a44d1119bf3669b0b7cf.json>).

<a id="claim-f8fd98012268c048abd84950"></a>
**q3** · supplied deployments · established

The observation is Search for finite 4 on the original array from index 3..
The recorded intent is preserve, supplied by {"kind": "control", "record": "9bfc9e5a067b3359096ba1265a4350c50333898abe8f0498f38401d8c95cdc34"}.
The domain is [{"args": ["3"], "expected": {"return": "1,false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Search for finite 4 on the original array from index 3."].

[Original evidence](<receipts/6e368429d6e560cc92c7296d247f64d1d0805b09287962312a75448c0bf71caf.json>).

<a id="claim-429ff1a27a21c88ae8ad57a4"></a>
**q4** · supplied deployments · established

The observation is Search the original array for NaN from index 1 through the double overload with tolerance 0.0, then replay its values as floats with the same integral start index..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "0,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "57d60d3c95cca40aa6adf535eabe0d3f228512126f0797960f6f198e5beba254"}.
The domain is [{"args": ["4"], "expected": {"return": "-1,-1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Search the original array for NaN from index 1 through the double overload with tolerance 0.0, then replay its values as floats with the same integral start index."].

[Original evidence](<receipts/12fcaeba9f8ab2f0cb9d62081ecab2705aa2c5d4a300723b374433c1d16b9828.json>).


<a id="entries"></a>
### Public entries

<a id="entry-2bd5ba644f8e65f2f75c4961"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

