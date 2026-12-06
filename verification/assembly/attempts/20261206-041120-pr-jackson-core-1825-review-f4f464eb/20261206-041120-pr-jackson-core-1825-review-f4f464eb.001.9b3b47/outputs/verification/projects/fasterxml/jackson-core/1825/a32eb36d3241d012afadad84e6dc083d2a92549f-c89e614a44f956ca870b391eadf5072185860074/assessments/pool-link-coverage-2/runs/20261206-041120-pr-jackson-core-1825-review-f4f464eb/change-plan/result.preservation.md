## Preservation review

- Registered checks [4 established](#claim-c9c86c116596ce69b5a157c7).
- Control checks [2 established](#claim-0672a892c4f0848929aae9e4).
- Allowed differences [q6](#claim-69e7cfc888924a994188b776).
  [q6](#claim-69e7cfc888924a994188b776) applies {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d8fe8e3c6cfb76eed0a6b59b01dbbb339eed0ab60ece204fa52a40ef6fb900e1"}.
- Established [q1](#claim-c9c86c116596ce69b5a157c7). On a fresh r, run link, release, final release. Query the link after each call.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-c9c86c116596ce69b5a157c7"></a>
**q1** · supplied deployments · established

The observation is On a fresh r, run link, release, final release. Query the link after each call..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ce236de3d9ccf8afdfd833da94c56395eda0fd14949dca33c2a1926b9f095dd3"}.
The domain is [{"args": ["q1"], "expected": {"return": "r|true:0,false:1,false:1|A(r,false)@2|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "On a fresh r, run link, release, final release. Query the link after each call."].

[Original evidence](<receipts/bafecfd47f43599f28909ee86dd35fa6c7174474f55f625681beb34d51ddb132.json>).

<a id="claim-c9508325f2625755daf5f1b9"></a>
**q2** · supplied deployments · established

The observation is Reverse only the first two calls of Q1. Run release, link, final release. Keep the recorder, queries and final release fixed..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "3735145c9674608696850b7a623548853efa855f29fd583905c8ee3437345f79"}.
The domain is [{"args": ["q2"], "expected": {"return": "r|false:0,true:0,false:1|A(r,false)@3|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the first two calls of Q1. Run release, link, final release. Keep the recorder, queries and final release fixed."].

[Original evidence](<receipts/8114adb998afb9487eb1fd2794a8a81cf6acb5ac10677df5d67dec1cc71afebf.json>).

<a id="claim-0672a892c4f0848929aae9e4"></a>
**q3** · supplied deployments · established

The observation is Release a fresh, never-linked r once. Query before and after..
The recorded intent is preserve, supplied by {"kind": "control", "record": "dc3d9a7bc3fd436476298cf8d79a1af8012af4f233684945f0296b1c6a47dcda"}.
The domain is [{"args": ["q3"], "expected": {"return": "false:0,false:0|[]|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Release a fresh, never-linked r once. Query before and after."].

[Original evidence](<receipts/6bad12a581e89691c4a16d7e68fe13f1f29e50aef2a31cda4cda841cb40eb0ca.json>).

<a id="claim-db9baa03a692ab5eb354be42"></a>
**q4** · supplied deployments · established

The observation is Link r to A. Try r.withPool(B) with a distinct non-null B, catch the exception, then release..
The recorded intent is preserve, supplied by {"kind": "control", "record": "78b1cc0a9a35adfe01ad32f2a27dc6c3da028788d43b7b875913e608a63b2edb"}.
The domain is [{"args": ["q4"], "expected": {"return": "IllegalStateException|true:0,false:1|A(r,false)|normal-release"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Link r to A. Try r.withPool(B) with a distinct non-null B, catch the exception, then release."].

[Original evidence](<receipts/d6a830f1d6caa80cac0489e946839853b77154daa0bcc843e4dcf7d81e11b183.json>).

<a id="claim-19d421ed10dfa8016caa8a99"></a>
**q5** · supplied deployments · established

The observation is Keep Q1’s link and releases on r. Before its first release, park a known byte array in r and link a second exact recycler s to B. Read both recyclers and the byte buffer after that release, then finish Q1 and release s..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "fcc02f32f45dc4eb792e923fb6eb15d7934c88fae081b98ba8512007039adcbd"}.
The domain is [{"args": ["q5"], "expected": {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Keep Q1’s link and releases on r. Before its first release, park a known byte array in r and link a second exact recycler s to B. Read both recyclers and the byte buffer after that release, then finish Q1 and release s."].

[Original evidence](<receipts/5642c965939a2e08a4ef4f82857f6fcfc4acf6002fb3428fc81f72eb2608e334.json>).

<a id="claim-69e7cfc888924a994188b776"></a>
**q6** · supplied deployments · established

The observation is Repeat Q4, changing only the rejected argument from B to null. Record whether the duplicate-link handler for IllegalStateException ran. Capture any other exception at the outer boundary and release in either case..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d8fe8e3c6cfb76eed0a6b59b01dbbb339eed0ab60ece204fa52a40ef6fb900e1"}.
The domain is [{"args": ["q6"], "expected": {"return": "IllegalStateException|duplicate-handler|true:0,false:1|A(r,false)|normal-release"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Repeat Q4, changing only the rejected argument from B to null. Record whether the duplicate-link handler for IllegalStateException ran. Capture any other exception at the outer boundary and release in either case."].

[Original evidence](<receipts/e80077e1b3480f9a32bb63de81c06c223f75892cad20b6f0574d4e3ae748a1e5.json>).


<a id="entries"></a>
### Public entries

<a id="entry-9715639b1ba820c3e4d556b3"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

