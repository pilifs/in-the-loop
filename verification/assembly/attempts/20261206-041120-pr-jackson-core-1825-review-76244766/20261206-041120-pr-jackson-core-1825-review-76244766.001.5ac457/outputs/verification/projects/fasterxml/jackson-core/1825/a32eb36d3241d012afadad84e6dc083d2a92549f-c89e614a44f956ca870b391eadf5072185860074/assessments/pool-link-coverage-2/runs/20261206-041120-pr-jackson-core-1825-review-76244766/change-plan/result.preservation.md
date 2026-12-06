## Preservation review

- Registered checks [4 established](#claim-b8501fabba65c48d6a8d54a1).
- Control checks [2 established](#claim-c1bec172fbf3406c02cd4867).
- Allowed differences [q6](#claim-a660a89accea8f720d855354).
  [q6](#claim-a660a89accea8f720d855354) applies {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d8fe8e3c6cfb76eed0a6b59b01dbbb339eed0ab60ece204fa52a40ef6fb900e1"}.
- Established [q1](#claim-b8501fabba65c48d6a8d54a1). On a fresh r, run link, release, final release. Query the link after each call.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-b8501fabba65c48d6a8d54a1"></a>
**q1** · supplied deployments · established

The observation is On a fresh r, run link, release, final release. Query the link after each call..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ce236de3d9ccf8afdfd833da94c56395eda0fd14949dca33c2a1926b9f095dd3"}.
The domain is [{"args": ["q1"], "expected": {"return": "r|true:0,false:1,false:1|A(r,false)@2|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh r, run link, release, final release. Query the link after each call."].

[Original evidence](<receipts/24b14c7a546a81516996fdc31344ab49f53d2a11d75a13e80f9ccc0c2d7b9796.json>).

<a id="claim-6d03752f4463fd2f4a4012db"></a>
**q2** · supplied deployments · established

The observation is Reverse only the first two calls of Q1. Run release, link, final release. Keep the recorder, queries and final release fixed..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3735145c9674608696850b7a623548853efa855f29fd583905c8ee3437345f79"}.
The domain is [{"args": ["q2"], "expected": {"return": "r|false:0,true:0,false:1|A(r,false)@3|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the first two calls of Q1. Run release, link, final release. Keep the recorder, queries and final release fixed."].

[Original evidence](<receipts/542c6690dd9c31f3f84133cbedfb0875754cefa7526161b18f1f452f9ec31b0b.json>).

<a id="claim-c1bec172fbf3406c02cd4867"></a>
**q3** · supplied deployments · established

The observation is Release a fresh, never-linked r once. Query before and after..
The recorded intent is preserve, supplied by {"kind": "control", "record": "dc3d9a7bc3fd436476298cf8d79a1af8012af4f233684945f0296b1c6a47dcda"}.
The domain is [{"args": ["q3"], "expected": {"return": "false:0,false:0|[]|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Release a fresh, never-linked r once. Query before and after."].

[Original evidence](<receipts/0cdead9e7f89962c5c4cee97cd3475ff0ced48d8a5cd920b523dc9234c52da0b.json>).

<a id="claim-a90ce2306c04be453ba23c12"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Try r.withPool(B) with a distinct non-null B, catch the exception, then release..
The recorded intent is preserve, supplied by {"kind": "control", "record": "78b1cc0a9a35adfe01ad32f2a27dc6c3da028788d43b7b875913e608a63b2edb"}.
The domain is [{"args": ["q4"], "expected": {"return": "IllegalStateException|true:0,false:1|A(r,false)|normal-release"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Try r.withPool(B) with a distinct non-null B, catch the exception, then release."].

[Original evidence](<receipts/2817ac7081b6e054afb3ed8827f17486d73bf2e055d52b6d4896d1aede620221.json>).

<a id="claim-21d3f65bcf1fa6c11135c7de"></a>
**q5** · supplied deployments · established

The observation is Keep Q1’s link and releases on r. Before its first release, park a known byte array in r and link a second exact recycler s to B. Read both recyclers and the byte buffer after that release, then finish Q1 and release s..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "fcc02f32f45dc4eb792e923fb6eb15d7934c88fae081b98ba8512007039adcbd"}.
The domain is [{"args": ["q5"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep Q1’s link and releases on r. Before its first release, park a known byte array in r and link a second exact recycler s to B. Read both recyclers and the byte buffer after that release, then finish Q1 and release s."].

[Original evidence](<receipts/d2e438487136b67681783a04f61d16137f1a17b936d359baf0a58801a269ccaa.json>).

<a id="claim-a660a89accea8f720d855354"></a>
**q6** · supplied deployments · established

The observation is Repeat Q4, changing only the rejected argument from B to null. Record whether the duplicate-link handler for IllegalStateException ran. Capture any other exception at the outer boundary and release in either case..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d8fe8e3c6cfb76eed0a6b59b01dbbb339eed0ab60ece204fa52a40ef6fb900e1"}.
The domain is [{"args": ["q6"], "expected": {"return": "IllegalStateException|duplicate-handler|true:0,false:1|A(r,false)|normal-release"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat Q4, changing only the rejected argument from B to null. Record whether the duplicate-link handler for IllegalStateException ran. Capture any other exception at the outer boundary and release in either case."].

[Original evidence](<receipts/95de0c1823e928b162f4adfa9bc4121a771de37a7a70f81491da4bb0a8683758.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b3495fb95c54c367410ed92c"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

