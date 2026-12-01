## Preservation review

- Registered checks [4 established](#claim-8219c1c5de9cbcf0422654f6).
- Control checks [1 established](#claim-513192566a577a7922e41fc9).
- Allowed differences [q1](#claim-8219c1c5de9cbcf0422654f6), [q2](#claim-489f9356e1c06b1e19888f4d), [q4](#claim-e3d7099c5d734320f08ec780), [q5](#claim-419f9c3df8af118559144c31).
  [q1](#claim-8219c1c5de9cbcf0422654f6) applies {"allowedChanges": [{"expectedNew": {"return": "1,7"}, "input": 0}]}. Source {"kind": "selected claim", "record": "67000153ebc7a61aaaa31adb1b03a96768dfc8403f3416d186409e82ff44fb03"}.
  [q2](#claim-489f9356e1c06b1e19888f4d) applies {"allowedChanges": [{"expectedNew": {"return": "miss"}, "input": 0}]}. Source {"kind": "selected claim", "record": "95be7a72ee9d56c0726c5c08c4e9fbd6cf1b91171a21a541cb43f29d815ea099"}.
  [q4](#claim-e3d7099c5d734320f08ec780) applies {"allowedChanges": [{"expectedNew": {"return": "dir(x/foo+[2003.05.20].(7).txt|true|1,7"}, "input": 0}]}. Source {"kind": "selected claim", "record": "27e06753342527656e89fca031542b7842136aa3b6c5b2ce3e8610b63a123658"}.
  [q5](#claim-419f9c3df8af118559144c31) applies {"allowedChanges": [{"expectedNew": {"return": "r-2003+05-7|false|1,7"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ffe3083669f26dfde7f96921dabb799381e66f472eb7b3585285209ff0d50992"}.
- Established [q1](#claim-8219c1c5de9cbcf0422654f6). Match `app.(7).log`.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-8219c1c5de9cbcf0422654f6"></a>
**q1** · supplied deployments · established

The observation is Match `app.(7).log`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "1,7"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "67000153ebc7a61aaaa31adb1b03a96768dfc8403f3416d186409e82ff44fb03"}.
The domain is [{"args": ["1"], "expected": {"return": "miss"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Match `app.(7).log`."].

[Original evidence](<receipts/db6d82b71999ac0c89ad4a7d97b1012ce640491fe1c18451dbe9c47edfd86896.json>).

<a id="claim-489f9356e1c06b1e19888f4d"></a>
**q2** · supplied deployments · established

The observation is Change only the candidate basename to `app.7.log`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "miss"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "95be7a72ee9d56c0726c5c08c4e9fbd6cf1b91171a21a541cb43f29d815ea099"}.
The domain is [{"args": ["2"], "expected": {"return": "2,7"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the candidate basename to `app.7.log`."].

[Original evidence](<receipts/dc5e92b4995a4fb5619bb5e52413be914ad292e107cbc95c33847e1830734d06.json>).

<a id="claim-513192566a577a7922e41fc9"></a>
**q3** · supplied deployments · established

The observation is Use `app-%i-log` and candidate `app-7-log`..
The recorded intent is preserve, supplied by {"kind": "control", "record": "fbcfdfdb19df391078e1061ec539392525e658a512d531fe413213ade9dc6995"}.
The domain is [{"args": ["3"], "expected": {"return": "1,7"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `app-%i-log` and candidate `app-7-log`."].

[Original evidence](<receipts/3c14032421fde18e824f3a5fd1c54b2c5d7285a9adb9355e6f1e5c7921c8f646.json>).

<a id="claim-e3d7099c5d734320f08ec780"></a>
**q4** · supplied deployments · established

The observation is Use `dir(x/foo+[%d{yyyy.MM.dd,UTC}].(%i).txt` and instant `2003-05-20T12:00:00Z`. Render index 7 with `convertMultipleArguments(instant,7)`, then compile both `toRegex()` and the fixed-date regex and match the rendered filename..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "dir(x/foo+[2003.05.20].(7).txt|true|1,7"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "27e06753342527656e89fca031542b7842136aa3b6c5b2ce3e8610b63a123658"}.
The domain is [{"args": ["4"], "expected": {"return": "PatternSyntaxException"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use `dir(x/foo+[%d{yyyy.MM.dd,UTC}].(%i).txt` and instant `2003-05-20T12:00:00Z`. Render index 7 with `convertMultipleArguments(instant,7)`, then compile both `toRegex()` and the fixed-date regex and match the rendered filename."].

[Original evidence](<receipts/d57c288071c8304b8eb2ca142d326c658f35d70f34bc775e254c1991042ff4b6.json>).

<a id="claim-419f9c3df8af118559144c31"></a>
**q5** · supplied deployments · established

The observation is Put the plus inside the date format instead: pattern `r-%d{yyyy+MM,UTC}-%i`, same instant and index 7. Compare generic and fixed-date regexes against the rendered `r-2003+05-7`..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "r-2003+05-7|false|1,7"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ffe3083669f26dfde7f96921dabb799381e66f472eb7b3585285209ff0d50992"}.
The domain is [{"args": ["5"], "expected": {"return": "r-2003+05-7|false|miss"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Put the plus inside the date format instead: pattern `r-%d{yyyy+MM,UTC}-%i`, same instant and index 7. Compare generic and fixed-date regexes against the rendered `r-2003+05-7`."].

[Original evidence](<receipts/cc75a1c7344dcc3431aafe0184a75ffe8357241ddc8ba4fd5a9bb08636dde63f.json>).


<a id="entries"></a>
### Public entries

<a id="entry-85993001534a11f813acc517"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

