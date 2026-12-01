## Preservation review

- Registered checks [5 established](#claim-404751cac13d211013d1d6cf).
- Control checks [1 established](#claim-c9de228c3cff0c87e409e71f).
- Allowed differences [q1](#claim-404751cac13d211013d1d6cf), [q2](#claim-f01bbe0cdb8a3b89dfb8d895), [q4](#claim-ee05286cdb2ef8c3730ef5e9).
  [q1](#claim-404751cac13d211013d1d6cf) applies {"allowedChanges": [{"expectedNew": {"return": "A|true|null|null|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5df20a48119e7873ee30e4ce92ef17103eef2d4cfe53351d7837ac1870d65bea"}.
  [q2](#claim-f01bbe0cdb8a3b89dfb8d895) applies {"allowedChanges": [{"expectedNew": {"return": "B|true|null|null|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "511700dac01f78fe65e10d51857f1ee014cf58b326f1a3b90b76a89028420aeb"}.
  [q4](#claim-ee05286cdb2ef8c3730ef5e9) applies {"allowedChanges": [{"expectedNew": {"return": "A|true|false|null|null|null"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a1bc58f444033489fa6ec7538be3a62325eb68722bf697d4ab636c933be37431"}.
- Established [q1](#claim-404751cac13d211013d1d6cf). Compose (A, B) and remove k.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-404751cac13d211013d1d6cf"></a>
**q1** · supplied deployments · established

The observation is Compose (A, B) and remove k..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "A|true|null|null|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5df20a48119e7873ee30e4ce92ef17103eef2d4cfe53351d7837ac1870d65bea"}.
The domain is [{"args": ["1"], "expected": {"return": "A|true|B|null|B"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Compose (A, B) and remove k."].

[Original evidence](<receipts/0307be15ef189fa5afd0af6546b42d7cef2eb0daa4ffdef08252f8045c641886.json>).

<a id="claim-f01bbe0cdb8a3b89dfb8d895"></a>
**q2** · supplied deployments · established

The observation is Reverse only the order in which the two maps are passed to compositeMap..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "B|true|null|null|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "511700dac01f78fe65e10d51857f1ee014cf58b326f1a3b90b76a89028420aeb"}.
The domain is [{"args": ["2"], "expected": {"return": "B|true|A|A|null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the order in which the two maps are passed to compositeMap."].

[Original evidence](<receipts/201ea1f89202b45b1e523559943283cb302ea974394aded706fd7f7d62a2fb7e.json>).

<a id="claim-c9de228c3cff0c87e409e71f"></a>
**q3** · supplied deployments · established

The observation is Remove absent key z using the same live view..
The recorded intent is preserve, supplied by {"kind": "control", "record": "58cd817d32cfc990b583826bf56838c33334003b527264769a4df59883033a34"}.
The domain is [{"args": ["3"], "expected": {"return": "A|false|A|A|B"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove absent key z using the same live view."].

[Original evidence](<receipts/6fca59df2c4798bc91f0367ecc942e419a03d5b3edc3856b13f6655baeeb15b5.json>).

<a id="claim-ee05286cdb2ef8c3730ef5e9"></a>
**q4** · supplied deployments · established

The observation is On fresh maps, keep the original key view and remove k twice..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "A|true|false|null|null|null"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a1bc58f444033489fa6ec7538be3a62325eb68722bf697d4ab636c933be37431"}.
The domain is [{"args": ["4"], "expected": {"return": "A|true|true|null|null|null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On fresh maps, keep the original key view and remove k twice."].

[Original evidence](<receipts/b7336a366a22ebc27ccd104d8ef3196437c1610f3021b2cabf5f3efc847f0998.json>).

<a id="claim-42c59cabff4dd0f0554cea12"></a>
**q5** · supplied deployments · established

The observation is Remove Map.entry(k,A) through m.entrySet() on the original colliding maps, then inspect m.get(k)..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "8b009213fe44cc8be9b842e13906f15f0e3bb33651aeee01c7705c607a018141"}.
The domain is [{"args": ["5"], "expected": {"return": "A|true|B|null|B"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove Map.entry(k,A) through m.entrySet() on the original colliding maps, then inspect m.get(k)."].

[Original evidence](<receipts/499f1ea3f07656e0b8b5c494d9a17be99cb18d3c304048eaf6e42fccf26d6821.json>).

<a id="claim-b8fbb8cf286dcbc3bee1e7ff"></a>
**q6** · supplied deployments · established

The observation is Remove Map.entry(k,B) from the composite entry set while A hides it. Inspect the second backing map..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9ac2ed3539f0b119e28f13e724db7a70ca517aee47eea447486bf8dc9ed1f249"}.
The domain is [{"args": ["6"], "expected": {"return": "A|false|A|A|null"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Remove Map.entry(k,B) from the composite entry set while A hides it. Inspect the second backing map."].

[Original evidence](<receipts/1d4d3bb74e1055d8c2bf5de0e01f5ab6e65ed56d862a5ce8fdc1eda846a3eb07.json>).


<a id="entries"></a>
### Public entries

<a id="entry-561dd3638d0ad960863b80e1"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

