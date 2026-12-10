# Proof Workflow review

Does the direct parser finish the document and diagnose each open template at EOF? Verify fragment nesting and disjoint form ownership as separate public properties.

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q11` · Both revisions lack exclusive ownership of the template’s input. Outer o returns b then c, and inner i returns b. The intended outer list is [c], and the intended inner list is [b]. Both revisions returned `table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]`. [Claim](#remaining-defect--q11) · [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json) · candidate [`RC-1a00a83e10`](../../../../../../../review-candidates.md#rc-1a00a83e10)
- `q12` · Both revisions lack fragment isolation for disjoint c. In a div fragment o returns [c] although this form has no descendants and its conforming list is empty. Both revisions returned `table(form#o),input#c o=[c]`. [Claim](#remaining-defect--q12) · [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json) · candidate [`RC-3a5c419d75`](../../../../../../../review-candidates.md#rc-3a5c419d75)

[Previous assessment](../first-evidence-v1/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `6d8d487efc57`.** The original JVM observation was `{"return": "html(head(template(template))) errors=1"}`.

**Landed revision `1eb02ea3948e`.** The original JVM observation was `{"return": "html(head(template(template)),body) errors=2"}`.

[Landed comparison](https://github.com/jhy/jsoup/compare/6d8d487efc573b132df4e12b94f0f0eea1d31451...1eb02ea3948ea7bc2aaac4019f615736f266828f) · [Submitted PR](https://github.com/jhy/jsoup/pull/2615) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q6

At EOF with two open templates, the parent leaves the document without a body and reports one error. The fix preserves the nesting, appends an empty body after head and reports two errors.

Parse <template><template> to EOF with error tracking. Read the document tree, then the error count.

The WPT nested-template tree and two template EOF errors fix the shell and recovery count. The jsoup count excludes WPT’s missing-doctype diagnostic on this fixture.

Falsifier — On the fix the inner template is a sibling, the body is absent, or the count differs from two.

Alternative implementation — A parser can retain both start tags and append body, yet finish recovery after a single template diagnostic.

Distinguishing public observation — Walk the exact head subtree and following body by index, read body emptiness and then the same parser’s error count.

Independent control — q9 parses the explicitly closed template/table. Both revisions return html(head(template(table)),body) errors=0.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/a46ec4b6e80d62cb7ac0e39dcac71b09d3b7e9859edfd99a5b75c34418b5a7bc.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(template))) errors=1"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(template)),body) errors=2"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Variation · q7

Changing only the inner start-tag name to table leaves the parent without a body or a diagnostic. The fix retains the table, appends an empty body and reports one error.

Parse <template><table> to EOF with the same observer.

EOF in table mode still has one outstanding template. The pinned table-mode test specifies the resulting tree, and the earlier q7 readback records jsoup’s counts.

Falsifier — The fix keeps the table but omits the empty body or the single diagnostic.

Alternative implementation — Recovery can work in template mode while the table EOF path bypasses the outstanding template.

Distinguishing public observation — Use the q6 caller, change only the second tag name and read the complete tree and error count.

Independent control — q9 parses the explicitly closed template/table. Both revisions return html(head(template(table)),body) errors=0.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/24c2ef8b6100687a5293bc76c089978b7190454c4a0be8bd5d75fc0813998af1.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(table))) errors=0"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(table)),body) errors=1"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Control · q9

With the table and template explicitly closed, both revisions retain the table under the template, append an empty body after head and record zero errors.

Parse <template><table></table></template> with the same EOF observer.

The end tags close the table and then its only enclosing template. No template remains open at EOF.

Falsifier — Either pin adds an error, omits the empty body, or changes the tree.

Alternative implementation — A parser that unconditionally diagnoses any document containing a template would preserve the closed tree while adding an error.

Distinguishing public observation — Read the indexed tree including the empty body, then getErrors().size() on the closed input.

Independent control — q3 parses the nested form starts in a fresh ordinary div. Both revisions retain only the empty form#a.

Remaining central question — Does EOF complete a template that is still open? q6 and q7 reach that path.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/ec708636adac7a2906de94951c7b67ee421414403f3b084cf2cfef2824339f9d.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template(table)),body) errors=0"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template(table)),body) errors=0"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Challenge · q6-closed-sibling

Both revisions keep the closed sibling first under head. Only the fix appends an empty body and reports two errors for the still-open pair. The parent reports one error and leaves html with only head.

Prepend one completed, labelled sibling to q6. Keep the two open templates, empty base URI, error limit and observer fixed.

An explicitly closed sibling consumes its end tag before the next template starts. It adds an ordered node and zero outstanding templates at EOF.

Falsifier — A missing or reordered sibling, a different shell or a changed error count on either side refutes the prediction.

Alternative implementation — A repair could emit one EOF diagnostic per template start ever seen. That would accidentally match q6.

Distinguishing public observation — The labelled closed sibling must survive as head.child(0), the open pair must start at head.child(1), and the count must equal the same side’s q6 count.

Independent control — q9 parses the explicitly closed template/table. Both revisions return html(head(template(table)),body) errors=0.

Independent control — q9

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/98e8b417e41b0f219ebd76a57430f88ce986a82e274d909661078ac16b10dd03.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "html(head(template#closed,template(template))) errors=1"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "html(head(template#closed,template(template)),body) errors=2"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Intent · q1

In a template fragment the parent drops the second form start. The fix keeps the second form as the sole child of the first.

Set the empty template’s html to <form id=a><form id=b>. Read its element tree.

The WPT template fragment constructs two nested form elements. The start-tag order determines which one encloses the other.

Falsifier — The fix drops b, places it beside a, or gives it a child.

Alternative implementation — The parser could keep both forms as siblings, giving a correct form count with incorrect nesting.

Distinguishing public observation — Read the receiver’s children by index and each form’s ID and direct children.

Independent control — q3 parses the nested form starts in a fresh ordinary div. Both revisions retain only the empty form#a.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/4971b0d5c44153db111a5716b33de299cc6cb528222e8bcbdc5e36c822cc366d.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "form#a"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "form#a(form#b)"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Variation · q2

Reversing only the two start tags makes b the parent’s sole form. The fix makes b outermost with a its sole child.

Reverse only the two start tags to <form id=b><form id=a>. Use the same fresh template and tree read.

Reversing the start tags swaps the identities occupying the two nesting positions.

Falsifier — The fix keeps a outermost or loses either ID. On the parent, the sole form must now be b.

Alternative implementation — A fixed choice of a as outer form would satisfy q1.

Distinguishing public observation — Read the template’s sole child ID and the exact children of that form after reversal.

Independent control — q3 parses the nested form starts in a fresh ordinary div. Both revisions retain only the empty form#a.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/b90065aa36e9d82b660f348083f6bb457b199de43a202cf3970bfc561a336211.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "form#b"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "form#b(form#a)"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Control · q3

In an ordinary div fragment both revisions keep only the first form, a.

Set an empty ordinary div receiver’s html to the first row’s <form id=a><form id=b>.

An already-open form suppresses a second form start in an ordinary div fragment.

Falsifier — Either revision returns a second form, drops a or changes its ID.

Alternative implementation — Enabling nested forms for every fragment would also nest them under div.

Distinguishing public observation — Read the div’s sole child, form#a, and verify that a is empty.

Independent control — q10 parses a document with a table form followed by c. Both revisions return table(form#o),input#c o=[c] with the original node.

Remaining central question — Does the template receiver preserve the second form and its correct position? q1 and q2 distinguish that behavior.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/9530ac88113a69de96f7d5e610dedbcb5774c60a431665c50996cb1234a6f52a.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "form#a"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "form#a"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Control · q10

Both revisions associate the disjoint input c with the table form in the ordinary document. The form’s sole control is the same c that follows the table.

Parse <table><form id=o></table><input id=c> as a document. Read the body children and the IDs from o.elements().

In this full document the HTML form pointer associates the later disjoint input. The unchanged disjoint-form test exercises this association.

Falsifier — c is a child of o, the form is missing, or the membership list differs from [c].

Alternative implementation — An observer that inspects only descendants would report an empty form and miss the parser-assigned owner.

Distinguishing public observation — Read body children in order followed by o.elements(), and compare its only element to the input by reference.

Independent control — q3 parses the nested form starts in a fresh ordinary div. Both revisions retain only the empty form#a.

Remaining central question — Does the parser exclude pointer-based links inside template contents and during fragment parsing? q11 and q12 distinguish these contexts.

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/48e96af401ffed1ff889cd810a9935e70082a8ed325fb78bb54c7417a7c60544.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Remaining defect · q11

Both revisions lack exclusive ownership of the template’s input. Outer o returns b then c, and inner i returns b. The intended outer list is [c], and the intended inner list is [b].

In row 10’s input string, insert <template><form id=i><input id=b></form></template> immediately before <input id=c>, then parse the whole document once. Read both forms’ control IDs.

A stored document form pointer may associate c outside the template. Inside template contents that pointer must not also attach b to o. The insertion code still adds controls to an existing pointer.

Falsifier — With the stated tree, a landed o=[c] and i=[b] refute the predicted leak. A different tree or membership order also refutes the exact prediction.

Alternative implementation — A correct DOM with b under i can conceal a second association with the disjoint outer form.

Distinguishing public observation — Read o.elements() and i.elements() in list order. Compare each control by identity with the DOM input carrying its ID.

Independent control — q10 parses a document with a table form followed by c. Both revisions return table(form#o),input#c o=[c] with the original node.

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/34270dbb013c56e4c5b626e628589263ab2dfb98a6121c3bf6901f58132ddbad.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

### Remaining defect · q12

Both revisions lack fragment isolation for disjoint c. In a div fragment o returns [c] although this form has no descendants and its conforming list is empty.

Pass row 10’s identical table/form/input string to html(String) on an empty ordinary div. Read its children and o.elements().

Parser-assigned disjoint ownership requires a null fragment context. Here Element.html(String) supplies a div as the context.

Falsifier — On the fix, the same two root children with o=[] refute the predicted fragment defect.

Alternative implementation — The same tree in document and fragment can conceal the document-only pointer rule being applied to both.

Distinguishing public observation — Read the div’s children by index, confirm c lies outside form o and compare o.elements() by identity with the disjoint DOM input.

Independent control — q10 parses a document with a table form followed by c. Both revisions return table(form#o),input#c o=[c] with the original node.

Independent control — q10

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/receipts/5313d4e2b105c6026aaa328d2226354ae447ca0991c9ddcea5d85083285510b7.json) · [Change plan](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)
- **fix** · finite original JVM · matched. {"return": "table(form#o),input#c o=[c]"} [Evidence](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/observations.json)

## Preservation and coverage

Registered controls include q9, q3, q10.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 57.7 minutes after submission.

[Change-plan attempt 20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

[`20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53` job specification](../../../../../../../jobs/2026/12/10/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53.json)

[Execution record and original classpath](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/execution.json)

Directed historical reassessment. The same-pin verification/projects/jhy/jsoup/2615/6d8d487efc573b132df4e12b94f0f0eea1d31451-1eb02ea3948ea7bc2aaac4019f615736f266828f/review.md records q1–q12. The earlier verification/projects/jhy/jsoup/2615/6d8d487efc573b132df4e12b94f0f0eea1d31451-1eb02ea3948ea7bc2aaac4019f615736f266828f/assessments/first-evidence-v1/review.md binds q6 and q9 and separately reports a four-selector structure and ordinary-owner result. Each historical conclusion retains its own receipt.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
