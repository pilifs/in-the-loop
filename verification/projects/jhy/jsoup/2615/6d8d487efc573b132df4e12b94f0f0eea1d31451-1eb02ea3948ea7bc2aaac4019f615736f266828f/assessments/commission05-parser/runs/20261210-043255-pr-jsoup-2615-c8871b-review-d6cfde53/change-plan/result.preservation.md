## Preservation review

- Registered checks [7 established](#claim-e3e7530f592405136c2ffa84).
- Control checks [3 established](#claim-096a66f66f2a42b1a518a49e).
- Allowed differences [q6](#claim-e3e7530f592405136c2ffa84), [q7](#claim-45d6b784f5c7d926523fd2c5), [q6-closed-sibling](#claim-1954a31898884078381b2862), [q1](#claim-e2c7c0d10b4ddc646a821b59), [q2](#claim-037e8d405fc33938955d8bb0).
  [q6](#claim-e3e7530f592405136c2ffa84) applies {"allowedChanges": [{"expectedNew": {"return": "html(head(template(template)),body) errors=2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "a6c518784e7fd3c3b146a812671a36b8e2cbd353defc326a5187ea44f724e472"}.
  [q7](#claim-45d6b784f5c7d926523fd2c5) applies {"allowedChanges": [{"expectedNew": {"return": "html(head(template(table)),body) errors=1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "b63c5feb8117b89739a34716503ab6bfccb58fed1ee329419465da34cac0e14b"}.
  [q6-closed-sibling](#claim-1954a31898884078381b2862) applies {"allowedChanges": [{"expectedNew": {"return": "html(head(template#closed,template(template)),body) errors=2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "eb8b6acf0e7e7883d03cbf4ea999ba514bd8756c713f5ca62d3b58619a5c6300"}.
  [q1](#claim-e2c7c0d10b4ddc646a821b59) applies {"allowedChanges": [{"expectedNew": {"return": "form#a(form#b)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "2caea32cabb117acd1ef5e94c2778f2805c64ecb71c0179b2d213fa8240a836f"}.
  [q2](#claim-037e8d405fc33938955d8bb0) applies {"allowedChanges": [{"expectedNew": {"return": "form#b(form#a)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "37aca3b196b94ede9c2ab726ca85a96d145ee68f1a575b8339c98d32224ec624"}.
- Established [q6](#claim-e3e7530f592405136c2ffa84). Parse <template><template> to EOF with error tracking. Read the document tree, then the error count.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-e3e7530f592405136c2ffa84"></a>
**q6** · supplied deployments · established

The observation is Parse <template><template> to EOF with error tracking. Read the document tree, then the error count..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "html(head(template(template)),body) errors=2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "a6c518784e7fd3c3b146a812671a36b8e2cbd353defc326a5187ea44f724e472"}.
The domain is [{"args": ["document-eof", "<template><template>"], "expected": {"return": "html(head(template(template))) errors=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><template> to EOF with error tracking. Read the document tree, then the error count."].

[Original evidence](<receipts/a46ec4b6e80d62cb7ac0e39dcac71b09d3b7e9859edfd99a5b75c34418b5a7bc.json>).

<a id="claim-096a66f66f2a42b1a518a49e"></a>
**q9** · supplied deployments · established

The observation is Parse <template><table></table></template> with the same EOF observer..
The recorded intent is preserve, supplied by {"kind": "control", "record": "2031dc377152820b04aaa142190288e9c296e7c6e07615bcc2d5d1725c6cf651"}.
The domain is [{"args": ["document-eof", "<template><table></table></template>"], "expected": {"return": "html(head(template(table)),body) errors=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><table></table></template> with the same EOF observer."].

[Original evidence](<receipts/ec708636adac7a2906de94951c7b67ee421414403f3b084cf2cfef2824339f9d.json>).

<a id="claim-45d6b784f5c7d926523fd2c5"></a>
**q7** · supplied deployments · established

The observation is Parse <template><table> to EOF with the same observer..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "html(head(template(table)),body) errors=1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "b63c5feb8117b89739a34716503ab6bfccb58fed1ee329419465da34cac0e14b"}.
The domain is [{"args": ["document-eof", "<template><table>"], "expected": {"return": "html(head(template(table))) errors=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><table> to EOF with the same observer."].

[Original evidence](<receipts/24c2ef8b6100687a5293bc76c089978b7190454c4a0be8bd5d75fc0813998af1.json>).

<a id="claim-1954a31898884078381b2862"></a>
**q6-closed-sibling** · supplied deployments · established

The observation is Prepend one completed, labelled sibling to q6. Keep the two open templates, empty base URI, error limit and observer fixed..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "html(head(template#closed,template(template)),body) errors=2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "eb8b6acf0e7e7883d03cbf4ea999ba514bd8756c713f5ca62d3b58619a5c6300"}.
The domain is [{"args": ["document-eof", "<template id=closed></template><template><template>"], "expected": {"return": "html(head(template#closed,template(template))) errors=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Prepend one completed, labelled sibling to q6. Keep the two open templates, empty base URI, error limit and observer fixed."].

[Original evidence](<receipts/98e8b417e41b0f219ebd76a57430f88ce986a82e274d909661078ac16b10dd03.json>).

<a id="claim-e2c7c0d10b4ddc646a821b59"></a>
**q1** · supplied deployments · established

The observation is Set the empty template’s html to <form id=a><form id=b>. Read its element tree..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "form#a(form#b)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "2caea32cabb117acd1ef5e94c2778f2805c64ecb71c0179b2d213fa8240a836f"}.
The domain is [{"args": ["fragment-tree", "template", "<form id=a><form id=b>"], "expected": {"return": "form#a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set the empty template’s html to <form id=a><form id=b>. Read its element tree."].

[Original evidence](<receipts/4971b0d5c44153db111a5716b33de299cc6cb528222e8bcbdc5e36c822cc366d.json>).

<a id="claim-037e8d405fc33938955d8bb0"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two start tags to <form id=b><form id=a>. Use the same fresh template and tree read..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "form#b(form#a)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "37aca3b196b94ede9c2ab726ca85a96d145ee68f1a575b8339c98d32224ec624"}.
The domain is [{"args": ["fragment-tree", "template", "<form id=b><form id=a>"], "expected": {"return": "form#b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two start tags to <form id=b><form id=a>. Use the same fresh template and tree read."].

[Original evidence](<receipts/b90065aa36e9d82b660f348083f6bb457b199de43a202cf3970bfc561a336211.json>).

<a id="claim-2f0c345e4fe122f2144034c9"></a>
**q3** · supplied deployments · established

The observation is Set an empty ordinary div receiver’s html to the first row’s <form id=a><form id=b>..
The recorded intent is preserve, supplied by {"kind": "control", "record": "0ddeab627494cdd114027af558479fc66703264781777d3e58f9dd7dc206c729"}.
The domain is [{"args": ["fragment-tree", "div", "<form id=a><form id=b>"], "expected": {"return": "form#a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set an empty ordinary div receiver’s html to the first row’s <form id=a><form id=b>."].

[Original evidence](<receipts/9530ac88113a69de96f7d5e610dedbcb5774c60a431665c50996cb1234a6f52a.json>).

<a id="claim-d95873b26d10bc5a296092b1"></a>
**q10** · supplied deployments · established

The observation is Parse <table><form id=o></table><input id=c> as a document. Read the body children and the IDs from o.elements()..
The recorded intent is preserve, supplied by {"kind": "control", "record": "875b2a7846c94957aa98e14556ec927b9c738c794987a7fccdc76babd3a5f752"}.
The domain is [{"args": ["document-owners", "<table><form id=o></table><input id=c>"], "expected": {"return": "table(form#o),input#c o=[c]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <table><form id=o></table><input id=c> as a document. Read the body children and the IDs from o.elements()."].

[Original evidence](<receipts/48e96af401ffed1ff889cd810a9935e70082a8ed325fb78bb54c7417a7c60544.json>).

<a id="claim-9ae9b4250bc7b98e414be914"></a>
**q11** · supplied deployments · established

The observation is In row 10’s input string, insert <template><form id=i><input id=b></form></template> immediately before <input id=c>, then parse the whole document once. Read both forms’ control IDs..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "dbf5b829fa54ee139b720d570eab70e981fc255eb97b5cb75106f64ebb7cc810"}.
The domain is [{"args": ["document-owners", "<table><form id=o></table><template><form id=i><input id=b></form></template><input id=c>"], "expected": {"return": "table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In row 10’s input string, insert <template><form id=i><input id=b></form></template> immediately before <input id=c>, then parse the whole document once. Read both forms’ control IDs."].

[Original evidence](<receipts/34270dbb013c56e4c5b626e628589263ab2dfb98a6121c3bf6901f58132ddbad.json>).

<a id="claim-12fd21a28d81f7db44d369bf"></a>
**q12** · supplied deployments · established

The observation is Pass row 10’s identical table/form/input string to html(String) on an empty ordinary div. Read its children and o.elements()..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "9e7675051af5a6419c676538e4bff253955a4ccbf6a48563d63aa9d5ece78128"}.
The domain is [{"args": ["fragment-owners", "div", "<table><form id=o></table><input id=c>"], "expected": {"return": "table(form#o),input#c o=[c]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass row 10’s identical table/form/input string to html(String) on an empty ordinary div. Read its children and o.elements()."].

[Original evidence](<receipts/5313d4e2b105c6026aaa328d2226354ae447ca0991c9ddcea5d85083285510b7.json>).


<a id="entries"></a>
### Public entries

<a id="entry-beb6e16fc7d58d4746d86475"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

