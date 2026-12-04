# Proof Workflow review

Check the template fragment's form tree, document completion and diagnostics at EOF, and ownership of disjoint controls in documents and fragments.

**Primary intent — covered.** the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.util.ArrayList.<init>(I)V@jdk-21.0.13 (java.util.ArrayList.<init>(int) at org.jsoup.parser.ParseErrorList.<init>:16). With --gaps assume it assumes instead that java.util.ArrayList.<init>(int) constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `6d8d487efc57`.** The original JVM observation was `{"return": "form#a"}`.

**Landed revision `1eb02ea3948e`.** The original JVM observation was `{"return": "form#a(form#b)"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/6d8d487efc573b132df4e12b94f0f0eea1d31451...1eb02ea3948ea7bc2aaac4019f615736f266828f) · [Submitted PR](https://github.com/jhy/jsoup/pull/2615) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The parent returns form#a. The landed revision returns form#a(form#b).

Set the empty template’s html to <form id=a><form id=b>. Read its element tree.

The WPT template fragment nests both start tags. The first form stays open when the second arrives.

Falsifier — The fix drops b, places it beside a, or gives it a child.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/b671936bcc9f61efed3e5b8e6981561f303e1fc687e5a033142d6ab31f23fcd5.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "form#a"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "form#a(form#b)"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Variation · q2

The parent returns form#b. The landed revision returns form#b(form#a).

Reverse only the two start tags to <form id=b><form id=a>. Use the same fresh template and tree read.

The first token still opens the parent. The IDs distinguish a genuine reversal from a fixed choice of outer form.

Falsifier — The fix keeps a outermost or loses either ID. On the parent, the sole form must now be b.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/bd7c0a1bfff1fa7fd9b4291c441090b2b15dc3c6f1101f6a93d5eba2af953a06.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "form#b"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "form#b(form#a)"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Control · q3

Both pins return form#a.

Set an empty ordinary div receiver’s html to the first row’s <form id=a><form id=b>.

In an ordinary HTML fragment the first open form suppresses the second start tag.

Falsifier — Either revision returns a second form, drops a or changes its ID.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/18f96432e589ae87fadb838afa224feec76afbe0cf0da6198680ce1a0a327309.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "form#a"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "form#a"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Intent · q4

The parent returns <form><div>EF</div></form>. The landed revision returns <form><div>E</div></form>F.

Set the template’s html to <form><div>E</form>F. Read compact template.html() preserving the positions of E and F.

Closing the in-scope form in template contents finishes its open div. The next text belongs after the form. The parent removes only the form from its stack.

Falsifier — On the fix F is inside the div, precedes the form, or disappears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/85e4e24e1a29b2a3ce0680ea33e51d424cd771a0c44c5dd6301a02e1a341c4f2.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "<form><div>EF</div></form>"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "<form><div>E</div></form>F"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Challenge · q5

The parent returns html(head(template(table)),body(form#live(input#c))) name=outside templateControls=absent live=[c]. The landed revision returns html(head(template(table(form))),body(form#live(input#c))) name=outside templateControls=[] live=[c].

Parse <template><table><form></table></template><form id=live><input id=c name=outside></form> as a document. Read the tree and input name, then each form’s elements().

WPT places a form under the template’s table. Giving the following input an explicit enclosing form gives a positive ownership check. Exactly the live form must return that input.

Falsifier — The fix drops either form, loses c, or returns c from the template form. A live form that fails to return the same c object also refutes it.

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/a381afea75d41cc7ca0a5c492a70f02c736d17adc138cadae5282653e368b930.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(table)),body(form#live(input#c))) name=outside templateControls=absent live=[c]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(table(form))),body(form#live(input#c))) name=outside templateControls=[] live=[c]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Intent · q6

The parent returns html(head(template(template))) errors=1. The landed revision returns html(head(template(template)),body) errors=2.

Parse <template><template> to EOF with error tracking. Read the document tree, then the error count.

WPT puts an empty body after the head and records an EOF error for each still-open template. The parent stops after popping the inner one.

Falsifier — On the fix the inner template is a sibling, the body is absent, or the count differs from two.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/7023a88658b9e300766cec52254cd2a71801b1c8047690d3330f8a68ca404e29.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(template))) errors=1"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(template)),body) errors=2"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Intent · q7

The parent returns html(head(template(table))) errors=0. The landed revision returns html(head(template(table)),body) errors=1.

Parse <template><table> to EOF with the same observer.

EOF in table mode must reach the pending template. One template needs recovery before the parser can finish the document.

Falsifier — The fix keeps the table but omits the empty body or the single diagnostic.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/f74376ad5c66924bf5318617c1163e008ef92099ff3888d410352a940eec5ae3.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(table))) errors=0"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(table)),body) errors=1"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Challenge · q8

The parent returns pairs=16 html=[head] errors=1. The landed revision returns pairs=16 html=[head,body] errors=16.

Parse 16 repetitions of <template><div> followed immediately by EOF. Walk the single-child chain from head, then inspect the direct children of html and count errors.

The input has 16 distinct unclosed templates. Each needs its own diagnostic. The parent stops after its first pop with 15 template modes left.

Falsifier — Either tree loses or flattens a pair, the fix lacks its empty body, or recovery stops after fewer than 16 errors.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/37f850726ec9fa408f91e3a30b5a45a835efd38a01589e85769792c45582766e.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pairs=16 html=[head] errors=1"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "pairs=16 html=[head,body] errors=16"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Control · q9

Both pins return html(head(template(table)),body) errors=0.

Parse <template><table></table></template> with the same EOF observer.

The two explicit end tags close the table and template in reverse nesting order. EOF has no template to recover.

Falsifier — Either pin adds an error, omits the empty body, or changes the tree.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/3a7e2168fd4131c1d221a2aebd3f1055907d0ff776a1673d41ac833dac326acb.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(table)),body) errors=0"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(table)),body) errors=0"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Control · q10

Both pins return table(form#o),input#c o=[c].

Parse <table><form id=o></table><input id=c> as a document. Read the body children and the IDs from o.elements().

In a document the parser can associate a later input with the table form even though the form has no children. The unchanged jsoup disjoint-form test checks this association and its order.

Falsifier — c is a child of o, the form is missing, or the membership list differs from [c].

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/933adcc4e3291c6af8eadcf68237229a7a016ba29dc7a7ef759b0f2313f497af.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Remaining defect · q11

Both pins return table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b].

In row 10’s input string, insert <template><form id=i><input id=b></form></template> immediately before <input id=c>, then parse the whole document once. Read both forms’ control IDs.

The ownership rule gives o only [c] and i only [b]. The stored outer-form pointer survives the template and jsoup still links b to it during insertion. b is outside the subtree of o.

Falsifier — With the stated tree, a landed o=[c] and i=[b] refute the predicted leak. A different tree or membership order also refutes the exact prediction.

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/702cd73eb433e5e3994e1fb960d2679acd6700e0031770eb944a1b9eea04a8d6.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Remaining defect · q12

Both pins return table(form#o),input#c o=[c].

Pass row 10’s identical table/form/input string to html(String) on an empty ordinary div. Read its children and o.elements().

The HTML fragment algorithm excludes parser-assigned ownership for a non-descendant. The conforming list is empty. Both pins appear to retain the table form’s pointer and link c even in this fragment.

Falsifier — On the fix, the same two root children with o=[] refute the predicted fragment defect.

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/receipts/5274a873f8dc8cd9716f9ef74f73c112f0d714c52d3007bf565162fd5b3f0179.json) · [Change plan](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)
- **fix** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json)

### Formal obligation · eof-depth

At each depth from 1 through 16 the landed parser preserves every template/div pair, ends the head with an empty body after it, and reports one error per pair. The registered depth-16 parent tree refutes that property on the parent.

A fresh Parser.htmlParser().setTrackErrors(100) parses depth repetitions of <template><div> to EOF with an empty base URI. The predicate inspects the exact chain and empty innermost div, the ordered head and empty body, and the error count. The strict target takes one integer depth from 1 through 16, with unwind 32 and array bound 96. Direct JVM checks use depths 1, 8 and 16.

Each start-tag pair adds a sole template and div. With no end tags each template requires one recovery diagnostic before the document is finished. The explicitly closed template/table in q9 supplies the zero-error control.

Falsifier — A depth in the registered range that loses a pair, retains a child in the last div, omits the empty body, or returns a different diagnostic count.

Independent control — q9

- **parent** · finite original JVM · refuted by original JVM. 3 direct predicate readbacks. Violating input(s) 16. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.util.ArrayList.<init>(I)V@jdk-21.0.13 (java.util.ArrayList.<init>(int) at org.jsoup.parser.ParseErrorList.<init>:16). With --gaps assume it assumes instead that java.util.ArrayList.<init>(int) constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption`. [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 3 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-constructor:java.util.ArrayList.<init>(I)V@jdk-21.0.13 (java.util.ArrayList.<init>(int) at org.jsoup.parser.ParseErrorList.<init>:16). With --gaps assume it assumes instead that java.util.ArrayList.<init>(int) constructs the object and does nothing else: it throws nothing and keeps nothing of its arguments, and the verdict names the assumption`. [Evidence](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/native-fix.json)

## Preservation and coverage

Registered controls include q3, q9, q10.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property eof-depth.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 776.1 minutes after submission.

Earlier stop in `20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee`. public parent q6: org.jsoup.Jsoup did not load from jsoup-1.24.1-SNAPSHOT.jar. 

[`20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee` job specification](../../../../../jobs/2026/12/03/20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee.json)

Earlier stop in `20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8`. step 2 (Qualify the paired template and form predictions) exited 1, expected 0

[`20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8` job specification](../../../../../jobs/2026/12/03/20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8.json)

[Change-plan attempt 20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json)

[`20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80` job specification](../../../../../jobs/2026/12/03/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80.json)

[Execution record and original classpath](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
