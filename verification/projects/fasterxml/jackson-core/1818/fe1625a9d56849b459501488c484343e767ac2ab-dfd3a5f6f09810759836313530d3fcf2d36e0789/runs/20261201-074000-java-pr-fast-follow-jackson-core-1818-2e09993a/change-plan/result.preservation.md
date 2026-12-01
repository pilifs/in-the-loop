## Preservation review

- Registered checks [6 established](#claim-b39e7fb1d82c78218b88adc4).
- Control checks [1 established](#claim-37f3abcd179b2899d5c8590d).
- Allowed differences [q1](#claim-b39e7fb1d82c78218b88adc4), [q4](#claim-ca92cbf3f86a2271b2975539), [q6](#claim-2a5c8006ee0822a32195c649), [q7](#claim-1ac0a2820a094153f07e5577).
  [q1](#claim-b39e7fb1d82c78218b88adc4) applies {"allowedChanges": [{"expectedNew": {"return": "true,3fb999999999999a"}, "input": 0}]}. Source {"kind": "selected claim", "record": "df03f54ee12ba8ab7df86b4b458ad444e3ba6148f2090492bd1e5e2a73f324b3"}.
  [q4](#claim-ca92cbf3f86a2271b2975539) applies {"allowedChanges": [{"expectedNew": {"return": "true,3fb999999999999a,80000000,8000000000000000,END_ARRAY"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b6ec9fdf6592267ee2c78e0814b96965a114097897aa4776f9d438967e502f5f"}.
  [q6](#claim-2a5c8006ee0822a32195c649) applies {"allowedChanges": [{"expectedNew": {"return": "true,9007199254740992"}, "input": 0}]}. Source {"kind": "selected claim", "record": "75c28143e77adfb21aaa20fb978869ba2502b60b773e8294adc67252504a95c0"}.
  [q7](#claim-1ac0a2820a094153f07e5577) applies {"allowedChanges": [{"expectedNew": {"return": "true,9223372036854775807"}, "input": 0}]}. Source {"kind": "selected claim", "record": "64f843145964592884798116d402a58e98aaa8f02e9f11d5250bad98318a183d"}.
- Established [q1](#claim-b39e7fb1d82c78218b88adc4). Call getFloatValue(), then getDoubleValue().
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-b39e7fb1d82c78218b88adc4"></a>
**q1** · supplied deployments · established

The observation is Call getFloatValue(), then getDoubleValue()..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,3fb999999999999a"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "df03f54ee12ba8ab7df86b4b458ad444e3ba6148f2090492bd1e5e2a73f324b3"}.
The domain is [{"args": ["1"], "expected": {"return": "true,3fb99999a0000000"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Call getFloatValue(), then getDoubleValue()."].

[Original evidence](<receipts/096b7c3d01feee90bbfcc690f117888157848071026c3e9483e01aae9e7eb690.json>).

<a id="claim-fdb3ed9fe6008f83a46e037b"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two getter calls..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "2a5c6e3569683b0bfa2998d4b40717057207d5202c896da0fdc462cb31bf28f2"}.
The domain is [{"args": ["2"], "expected": {"return": "true,3fb999999999999a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two getter calls."].

[Original evidence](<receipts/52d76bca67733e35ad92e6f0d261386af0af3d1f5d180049701e66c4a4729624.json>).

<a id="claim-37f3abcd179b2899d5c8590d"></a>
**q3** · supplied deployments · established

The observation is Use the integer literal 123456789012345678901234567890. Call getNumberType(), getDoubleValue(), then getBigIntegerValue()..
The recorded intent is preserve, supplied by {"kind": "control", "record": "4bb60751a15bb9afde7f28268b3e8a38276c766638626fb90d662b53764dc23b"}.
The domain is [{"args": ["3"], "expected": {"return": "BIG_INTEGER,true,123456789012345678901234567890"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the integer literal 123456789012345678901234567890. Call getNumberType(), getDoubleValue(), then getBigIntegerValue()."].

[Original evidence](<receipts/3277808193306f0a6cba424e1d6ae5d4ddac7ecfa0e78123e8f208e68aa90206.json>).

<a id="claim-ca92cbf3f86a2271b2975539"></a>
**q4** · supplied deployments · established

The observation is Parse [0.1,-0.0]. Use the intent getter order on the first token. Advance, repeat on the second token and read END_ARRAY..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,3fb999999999999a,80000000,8000000000000000,END_ARRAY"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b6ec9fdf6592267ee2c78e0814b96965a114097897aa4776f9d438967e502f5f"}.
The domain is [{"args": ["4"], "expected": {"return": "true,3fb99999a0000000,80000000,8000000000000000,END_ARRAY"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse [0.1,-0.0]. Use the intent getter order on the first token. Advance, repeat on the second token and read END_ARRAY."].

[Original evidence](<receipts/526cccc8ca9f2da9774e8c9bbac989291bb0bc4700d31ebfd7c8f0024d0cb15e.json>).

<a id="claim-3ec55b5454b950e8f310832b"></a>
**q5** · supplied deployments · established

The observation is Enable JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS for NaN. Compare fresh parsers calling getBigIntegerValue() directly or after getIntValue()..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "86691d485ec366996f9109379187f573daaa5a4acc7e212563945d12e2d4717e"}.
The domain is [{"args": ["5"], "expected": {"return": "NumberFormatException,0,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Enable JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS for NaN. Compare fresh parsers calling getBigIntegerValue() directly or after getIntValue()."].

[Original evidence](<receipts/b6bd69fd09b40f9f08f12c5f4d2f4d8118abfe10c9cb6c8119b07a9114be1aa3.json>).

<a id="claim-2a5c8006ee0822a32195c649"></a>
**q6** · supplied deployments · established

The observation is Parse 9007199254740993.0. Force the exact decimal with getDecimalValue() before getLongValue()..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,9007199254740992"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "75c28143e77adfb21aaa20fb978869ba2502b60b773e8294adc67252504a95c0"}.
The domain is [{"args": ["6"], "expected": {"return": "true,9007199254740993"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse 9007199254740993.0. Force the exact decimal with getDecimalValue() before getLongValue()."].

[Original evidence](<receipts/7a529793182d87a8e94dea6b167f873789d80efbdafe8ed8699505f5d07032b9.json>).

<a id="claim-1ac0a2820a094153f07e5577"></a>
**q7** · supplied deployments · established

The observation is Repeat that decimal-first history with 9223372036854775808.0, exactly 2⁶³..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true,9223372036854775807"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "64f843145964592884798116d402a58e98aaa8f02e9f11d5250bad98318a183d"}.
The domain is [{"args": ["7"], "expected": {"return": "true,overflow"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat that decimal-first history with 9223372036854775808.0, exactly 2⁶³."].

[Original evidence](<receipts/f45f7d1b73268623ff062aa35e164a3f229e2e6a2ec631d5c9f5eb856bf0b09e.json>).


<a id="entries"></a>
### Public entries

<a id="entry-03e29318d09c15ae5369a865"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

