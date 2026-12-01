## Preservation review

- Registered checks [3 established](#claim-82bd9e1e80a826bd73c438f8).
- Control checks [1 established](#claim-98a43b5445c9478f35aa2640).
- Allowed differences [q1](#claim-82bd9e1e80a826bd73c438f8), [q2](#claim-787833a6ee5cc13e14de5150).
  [q1](#claim-82bd9e1e80a826bd73c438f8) applies {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "8c685cb2ce53874f4e883824545efcc731b7b3f858ab689b55b1311d2cddb480"}.
  [q2](#claim-787833a6ee5cc13e14de5150) applies {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ea97172d5fc53bb34875bac4908784a48df70c69ed11740c20bdeb766c4a05ce"}.
- Established [q1](#claim-82bd9e1e80a826bd73c438f8). Use the incomplete prefix `{"value":` and then the sentinel.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-82bd9e1e80a826bd73c438f8"></a>
**q1** · supplied deployments · established

The observation is Use the incomplete prefix `{"value":` and then the sentinel..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "8c685cb2ce53874f4e883824545efcc731b7b3f858ab689b55b1311d2cddb480"}.
The domain is [{"args": ["1"], "expected": {"return": "JsonIOException/sentinel,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use the incomplete prefix `{\"value\":` and then the sentinel."].

[Original evidence](<receipts/2f8beb3b8a8fdd713db4806689b4fe13cb4a8654d003c73e778e0cb7df8f1b69.json>).

<a id="claim-787833a6ee5cc13e14de5150"></a>
**q2** · supplied deployments · established

The observation is Change only the prefix to the empty string, keeping the throwing Reader..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "sentinel,0"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ea97172d5fc53bb34875bac4908784a48df70c69ed11740c20bdeb766c4a05ce"}.
The domain is [{"args": ["2"], "expected": {"return": "JsonIOException/sentinel,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Change only the prefix to the empty string, keeping the throwing Reader."].

[Original evidence](<receipts/922e49468f94dd5e1b525ad06c9ddf0db97e4e25db3c0be24928b50df50c5c41.json>).

<a id="claim-98a43b5445c9478f35aa2640"></a>
**q3** · supplied deployments · established

The observation is Use an ordinary StringReader containing only `[`, ending normally..
The recorded intent is preserve, supplied by {"kind": "control", "record": "3b8e84e0977b7368316aa5f1662a2a788bea688271b16445e134a99e9f9872f9"}.
The domain is [{"args": ["3"], "expected": {"return": "JsonSyntaxException/EOFException,0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Use an ordinary StringReader containing only `[`, ending normally."].

[Original evidence](<receipts/9ec4cc9c4a43d31f66f5c7fa3c4759542661288edbca7f4dc755d5c561563041.json>).

<a id="claim-73966276117c83be3ef0d18b"></a>
**q4** · supplied deployments · established

The observation is Supply valid input `1`; let the registered deserializer throw its own JsonIOException wrapping an IOException..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "fc0a6490d5d1231f953021c8a77e8ddc416ac21f132c3a8f356f0d6b60555953"}.
The domain is [{"args": ["4"], "expected": {"return": "callback,1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Supply valid input `1`; let the registered deserializer throw its own JsonIOException wrapping an IOException."].

[Original evidence](<receipts/a7b99583102df9afe0053158dce1087aef796d23a1756318a5ebf58868d4f605.json>).


<a id="entries"></a>
### Public entries

<a id="entry-72092e0b5dcee2ee55b23fdf"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

