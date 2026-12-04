## Preservation review

- Registered checks [9 established](#claim-5d0124aef7afa4418f058f1a).
- Control checks [3 established](#claim-e51129513b8a50875e3f5dd5).
- Allowed differences [q1](#claim-5d0124aef7afa4418f058f1a), [q2](#claim-40daf09ba713139067ed3bb9), [q4](#claim-c8652159f15273fb4067c914), [q5](#claim-faace0685fdda1fe767f4445), [q6](#claim-c7aca84ddac685a9849b14c6), [q7](#claim-772b9364808d0fe3561e02dd), [q8](#claim-eee2757d9a646bf15e066985).
  [q1](#claim-5d0124aef7afa4418f058f1a) applies {"allowedChanges": [{"expectedNew": {"return": "form#a(form#b)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "d714d8a4ee40cd3072262a12ec4fd74d078dc4c22afd671112b86f736388043a"}.
  [q2](#claim-40daf09ba713139067ed3bb9) applies {"allowedChanges": [{"expectedNew": {"return": "form#b(form#a)"}, "input": 0}]}. Source {"kind": "selected claim", "record": "eae881ed725c8c41d45492b4f10f67955a2bd5dc98274344532e7c81ff8221cf"}.
  [q4](#claim-c8652159f15273fb4067c914) applies {"allowedChanges": [{"expectedNew": {"return": "<form><div>E</div></form>F"}, "input": 0}]}. Source {"kind": "selected claim", "record": "84f386cd9e188e5365338f9c16c799ef8ef01f22746d5084f884d4e12cbe33cc"}.
  [q5](#claim-faace0685fdda1fe767f4445) applies {"allowedChanges": [{"expectedNew": {"return": "html(head(template(table(form))),body(form#live(input#c))) name=outside templateControls=[] live=[c]"}, "input": 0}]}. Source {"kind": "selected claim", "record": "ecb779bb8f86691ac4dfe956723665b96f4f7f3275761aa166a4f15d52b23043"}.
  [q6](#claim-c7aca84ddac685a9849b14c6) applies {"allowedChanges": [{"expectedNew": {"return": "html(head(template(template)),body) errors=2"}, "input": 0}]}. Source {"kind": "selected claim", "record": "3bdbafd4a2fdfa469bcbf1400e5bdd5d747423b9100d0d34b1d5ab6f2eb03ada"}.
  [q7](#claim-772b9364808d0fe3561e02dd) applies {"allowedChanges": [{"expectedNew": {"return": "html(head(template(table)),body) errors=1"}, "input": 0}]}. Source {"kind": "selected claim", "record": "5c62f5a851c921701ae4254ef14d99cbbf79073c7279c280876d21885ff98fb3"}.
  [q8](#claim-eee2757d9a646bf15e066985) applies {"allowedChanges": [{"expectedNew": {"return": "pairs=16 html=[head,body] errors=16"}, "input": 0}]}. Source {"kind": "selected claim", "record": "307af87e8430590cce04b65904fe75ad867d05e201a2a871e076110d8337de58"}.
- Established [q1](#claim-5d0124aef7afa4418f058f1a). Set the empty template’s html to <form id=a><form id=b>. Read its element tree.
- Public entries [1 of 1 in scope](#entries), [0 outside](#entries).
- Changed-method denominator **unavailable from this run**.

<a id="claims"></a>
### Claims and observations

<a id="claim-5d0124aef7afa4418f058f1a"></a>
**q1** · supplied deployments · established

The observation is Set the empty template’s html to <form id=a><form id=b>. Read its element tree..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "form#a(form#b)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "d714d8a4ee40cd3072262a12ec4fd74d078dc4c22afd671112b86f736388043a"}.
The domain is [{"args": ["fragment-tree", "template", "<form id=a><form id=b>"], "expected": {"return": "form#a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set the empty template’s html to <form id=a><form id=b>. Read its element tree."].

[Original evidence](<receipts/b671936bcc9f61efed3e5b8e6981561f303e1fc687e5a033142d6ab31f23fcd5.json>).

<a id="claim-40daf09ba713139067ed3bb9"></a>
**q2** · supplied deployments · established

The observation is Reverse only the two start tags to <form id=b><form id=a>. Use the same fresh template and tree read..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "form#b(form#a)"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "eae881ed725c8c41d45492b4f10f67955a2bd5dc98274344532e7c81ff8221cf"}.
The domain is [{"args": ["fragment-tree", "template", "<form id=b><form id=a>"], "expected": {"return": "form#b"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Reverse only the two start tags to <form id=b><form id=a>. Use the same fresh template and tree read."].

[Original evidence](<receipts/bd7c0a1bfff1fa7fd9b4291c441090b2b15dc3c6f1101f6a93d5eba2af953a06.json>).

<a id="claim-e51129513b8a50875e3f5dd5"></a>
**q3** · supplied deployments · established

The observation is Set an empty ordinary div receiver’s html to the first row’s <form id=a><form id=b>..
The recorded intent is preserve, supplied by {"kind": "control", "record": "41143d14bfbb74db053a97be8bd0e756798c0e7f65217137e2ef198188e7fab9"}.
The domain is [{"args": ["fragment-tree", "div", "<form id=a><form id=b>"], "expected": {"return": "form#a"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set an empty ordinary div receiver’s html to the first row’s <form id=a><form id=b>."].

[Original evidence](<receipts/18f96432e589ae87fadb838afa224feec76afbe0cf0da6198680ce1a0a327309.json>).

<a id="claim-c8652159f15273fb4067c914"></a>
**q4** · supplied deployments · established

The observation is Set the template’s html to <form><div>E</form>F. Read compact template.html() preserving the positions of E and F..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "<form><div>E</div></form>F"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "84f386cd9e188e5365338f9c16c799ef8ef01f22746d5084f884d4e12cbe33cc"}.
The domain is [{"args": ["fragment-markup", "template", "<form><div>E</form>F"], "expected": {"return": "<form><div>EF</div></form>"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Set the template’s html to <form><div>E</form>F. Read compact template.html() preserving the positions of E and F."].

[Original evidence](<receipts/85e4e24e1a29b2a3ce0680ea33e51d424cd771a0c44c5dd6301a02e1a341c4f2.json>).

<a id="claim-faace0685fdda1fe767f4445"></a>
**q5** · supplied deployments · established

The observation is Parse <template><table><form></table></template><form id=live><input id=c name=outside></form> as a document. Read the tree and input name, then each form’s elements()..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "html(head(template(table(form))),body(form#live(input#c))) name=outside templateControls=[] live=[c]"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "ecb779bb8f86691ac4dfe956723665b96f4f7f3275761aa166a4f15d52b23043"}.
The domain is [{"args": ["live-form", "<template><table><form></table></template><form id=live><input id=c name=outside></form>"], "expected": {"return": "html(head(template(table)),body(form#live(input#c))) name=outside templateControls=absent live=[c]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><table><form></table></template><form id=live><input id=c name=outside></form> as a document. Read the tree and input name, then each form’s elements()."].

[Original evidence](<receipts/a381afea75d41cc7ca0a5c492a70f02c736d17adc138cadae5282653e368b930.json>).

<a id="claim-c7aca84ddac685a9849b14c6"></a>
**q6** · supplied deployments · established

The observation is Parse <template><template> to EOF with error tracking. Read the document tree, then the error count..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "html(head(template(template)),body) errors=2"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "3bdbafd4a2fdfa469bcbf1400e5bdd5d747423b9100d0d34b1d5ab6f2eb03ada"}.
The domain is [{"args": ["document-eof", "<template><template>"], "expected": {"return": "html(head(template(template))) errors=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><template> to EOF with error tracking. Read the document tree, then the error count."].

[Original evidence](<receipts/7023a88658b9e300766cec52254cd2a71801b1c8047690d3330f8a68ca404e29.json>).

<a id="claim-772b9364808d0fe3561e02dd"></a>
**q7** · supplied deployments · established

The observation is Parse <template><table> to EOF with the same observer..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "html(head(template(table)),body) errors=1"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "5c62f5a851c921701ae4254ef14d99cbbf79073c7279c280876d21885ff98fb3"}.
The domain is [{"args": ["document-eof", "<template><table>"], "expected": {"return": "html(head(template(table))) errors=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><table> to EOF with the same observer."].

[Original evidence](<receipts/f74376ad5c66924bf5318617c1163e008ef92099ff3888d410352a940eec5ae3.json>).

<a id="claim-eee2757d9a646bf15e066985"></a>
**q8** · supplied deployments · established

The observation is Parse 16 repetitions of <template><div> followed immediately by EOF. Walk the single-child chain from head, then inspect the direct children of html and count errors..
The recorded intent is {"allowedChanges": [{"expectedNew": {"return": "pairs=16 html=[head,body] errors=16"}, "input": 0}]}, supplied by {"kind": "selected claim", "record": "307af87e8430590cce04b65904fe75ad867d05e201a2a871e076110d8337de58"}.
The domain is [{"args": ["nested-eof", "<template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div><template><div>"], "expected": {"return": "pairs=16 html=[head] errors=1"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse 16 repetitions of <template><div> followed immediately by EOF. Walk the single-child chain from head, then inspect the direct children of html and count errors."].

[Original evidence](<receipts/37f850726ec9fa408f91e3a30b5a45a835efd38a01589e85769792c45582766e.json>).

<a id="claim-33cc6be6c4de64c11440a276"></a>
**q9** · supplied deployments · established

The observation is Parse <template><table></table></template> with the same EOF observer..
The recorded intent is preserve, supplied by {"kind": "control", "record": "e784d0c2b65650f27f39056f6a6e08e37ba6bad41fa9aa447a0c72d570b635eb"}.
The domain is [{"args": ["document-eof", "<template><table></table></template>"], "expected": {"return": "html(head(template(table)),body) errors=0"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <template><table></table></template> with the same EOF observer."].

[Original evidence](<receipts/3a7e2168fd4131c1d221a2aebd3f1055907d0ff776a1673d41ac833dac326acb.json>).

<a id="claim-8e74b82de2f0d9972c8495f8"></a>
**q10** · supplied deployments · established

The observation is Parse <table><form id=o></table><input id=c> as a document. Read the body children and the IDs from o.elements()..
The recorded intent is preserve, supplied by {"kind": "control", "record": "f7d658f3226993b28104e22b1c438fdc15ad81e4f06e766e89f0cd21f851ff49"}.
The domain is [{"args": ["document-owners", "<table><form id=o></table><input id=c>"], "expected": {"return": "table(form#o),input#c o=[c]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Parse <table><form id=o></table><input id=c> as a document. Read the body children and the IDs from o.elements()."].

[Original evidence](<receipts/933adcc4e3291c6af8eadcf68237229a7a016ba29dc7a7ef759b0f2313f497af.json>).

<a id="claim-3152ce62cb7d1c425281a4aa"></a>
**q11** · supplied deployments · established

The observation is In row 10’s input string, insert <template><form id=i><input id=b></form></template> immediately before <input id=c>, then parse the whole document once. Read both forms’ control IDs..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "dfff3e61f3edf4299ec71c93cd2a1ff43eb8b9c34f7486f9d116fa42fe4ef196"}.
The domain is [{"args": ["document-owners", "<table><form id=o></table><template><form id=i><input id=b></form></template><input id=c>"], "expected": {"return": "table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "In row 10’s input string, insert <template><form id=i><input id=b></form></template> immediately before <input id=c>, then parse the whole document once. Read both forms’ control IDs."].

[Original evidence](<receipts/702cd73eb433e5e3994e1fb960d2679acd6700e0031770eb944a1b9eea04a8d6.json>).

<a id="claim-f16f9788bfec6175a5cf1c11"></a>
**q12** · supplied deployments · established

The observation is Pass row 10’s identical table/form/input string to html(String) on an empty ordinary div. Read its children and o.elements()..
The recorded intent is preserve, supplied by {"kind": "selected claim", "record": "ff131f6b0e30c1eba81a2c22a049008af7c5cb22afb33e726d43b0e3ecc06808"}.
The domain is [{"args": ["fragment-owners", "div", "<table><form id=o></table><input id=c>"], "expected": {"return": "table(form#o),input#c o=[c]"}}]. Recorded assumptions are ["Each input starts a fresh JVM with the receipt-bound JDK, original ordered JARs, and the case fixture.", "Pass row 10’s identical table/form/input string to html(String) on an empty ordinary div. Read its children and o.elements()."].

[Original evidence](<receipts/5274a873f8dc8cd9716f9ef74f73c112f0d714c52d3007bf565162fd5b3f0179.json>).


<a id="entries"></a>
### Public entries

<a id="entry-b908032c263f7a3522cc3da0"></a>
- `PublicCaller#observe([Ljava/lang/String;)Ljava/lang/String;` · in scope. public workflow.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

