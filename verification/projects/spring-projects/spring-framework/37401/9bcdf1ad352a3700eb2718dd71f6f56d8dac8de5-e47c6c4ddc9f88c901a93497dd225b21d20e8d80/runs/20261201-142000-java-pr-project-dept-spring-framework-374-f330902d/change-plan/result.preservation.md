## Preservation review

- Registered checks [3 established](#claim-5e2b37550979b1205a16798d).
- Control checks [1 established](#claim-5938a4ba51abbdfbbe9f7185).
- Allowed differences [q1](#claim-5e2b37550979b1205a16798d), [q4](#claim-45c501f0d1ad6ab7483a6afa).
  [q1](#claim-5e2b37550979b1205a16798d) applies {"allowedChanges": [{"expectedNew": {"return": "true"}, "input": 0}]}. Source {"kind": "selected claim", "record": "74681ef56f0f499c3db0006420c608d208c4930ea5f6ce80ce87deff156eb206"}.
  [q4](#claim-45c501f0d1ad6ab7483a6afa) applies {"allowedChanges": [{"expectedNew": {"return": "true|false|1|192"}, "input": 0}]}. Source {"kind": "selected claim", "record": "9dad91111dae860fe2aa3ca850a83864fc31cc8e5df43901e20baeb48b90b897"}.
- Established [q1](#claim-5e2b37550979b1205a16798d). c.equals(e)
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5e2b37550979b1205a16798d"></a>
**q1** · supplied deployments · established

The observation is c.equals(e).
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "74681ef56f0f499c3db0006420c608d208c4930ea5f6ce80ce87deff156eb206"}.
The domain is [{"args": ["1"], "expected": {"return": "false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "c.equals(e)"].

[Original evidence](<receipts/76b2f09647dc43e6cb9628f70543e010a2ff471c7faccaaaa41640de073024a8.json>).

<a id="claim-1dd20e383ac37d411d9679fc"></a>
**q2** · supplied deployments · established

The observation is Reverse only the receiver and argument to e.equals(c).
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "839e97266cedadb1e5377cfde09d61bbcfeda8b1a2d61c568ba0835b7f318f25"}.
The domain is [{"args": ["2"], "expected": {"return": "true"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the receiver and argument to e.equals(c)"].

[Original evidence](<receipts/e9007815e6411acf61982c3d2975faa02209d4c56fa98254d804e90929413203.json>).

<a id="claim-5938a4ba51abbdfbbe9f7185"></a>
**q3** · supplied deployments · established

The observation is Change e's value at b from 2 to 3.
The recorded intent is preserve, supplied by {"kind": "control", "record": "046f8222bdd7fccb623d9ea4a54b1323e517ed8a45ccb730d390fa08def2a066"}.
The domain is [{"args": ["3"], "expected": {"return": "false"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change e's value at b from 2 to 3"].

[Original evidence](<receipts/2d418aac3a52c49773c5a62c44b4c061a67de306460effcdab461c5a58d799b0.json>).

<a id="claim-45c501f0d1ad6ab7483a6afa"></a>
**q4** · supplied deployments · established

The observation is Add e, then c, to an initially empty HashSet. Record both add results and size. Also read c.hashCode().
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "true|false|1|192"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "9dad91111dae860fe2aa3ca850a83864fc31cc8e5df43901e20baeb48b90b897"}.
The domain is [{"args": ["4"], "expected": {"return": "true|true|2"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Add e, then c, to an initially empty HashSet. Record both add results and size. Also read c.hashCode()"].

[Original evidence](<receipts/8e8f9077988d9bdf8df2c3b389089f7cf4b5348bd67783650c0650d4554cbd96.json>).


<a id="entries"></a>
### Public entries

<a id="entry-c2c6ecea4b9b05e0cd6d852a"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

