# Template parsing and form ownership

On the landed revision, the first form in a template fragment contains the second in either input order. A closing form tag puts the following text outside the form. In the template-table document, the inserted form has no controls and the live form returns the same input object that appears in the body. At EOF the landed parser adds the empty body and reports 2, 1 and 16 errors for the nested-template, table and sixteen-pair inputs. Both revisions still give the outer form an extra control in the intervening-template and ordinary-fragment histories.

## Observations on the original JARs

The parent and landed columns show the public caller’s return values. The last column gives the registered control and its verdict in parent / landed order. Rows q3, q9 and q10 contain the three control readbacks. [Recorded observations](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json) · [Histories and literal inputs](public/comparison.json)

| Row | Parent | Landed | Control, parent / landed |
|---|---|---|---|
| q1 · Nested starts | `form#a` | `form#a(form#b)` | q3 · matched / matched |
| q2 · Reversed starts | `form#b` | `form#b(form#a)` | q3 · matched / matched |
| q3 · Ordinary div | `form#a` | `form#a` | q3 · matched / matched |
| q4 · End tag and text | `<form><div>EF</div></form>` | `<form><div>E</div></form>F` | q3 · matched / matched |
| q5 · Template table and live form | `html(head(template(table)),body(form#live(input#c))) name=outside templateControls=absent live=[c]` | `html(head(template(table(form))),body(form#live(input#c))) name=outside templateControls=[] live=[c]` | q10 · matched / matched |
| q6 · Two open templates | `html(head(template(template))) errors=1` | `html(head(template(template)),body) errors=2` | q9 · matched / matched |
| q7 · Table at EOF | `html(head(template(table))) errors=0` | `html(head(template(table)),body) errors=1` | q9 · matched / matched |
| q8 · Sixteen pairs | `pairs=16 html=[head] errors=1` | `pairs=16 html=[head,body] errors=16` | q9 · matched / matched |
| q9 · Explicit end tags | `html(head(template(table)),body) errors=0` | `html(head(template(table)),body) errors=0` | q9 · matched / matched |
| q10 · Disjoint document input | `table(form#o),input#c o=[c]` | `table(form#o),input#c o=[c]` | q10 · matched / matched |
| q11 · Intervening template | `table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]` | `table(form#o),template(form#i(input#b)),input#c o=[b,c] i=[b]` | q10 · matched / matched |
| q12 · Disjoint fragment input | `table(form#o),input#c o=[c]` | `table(form#o),input#c o=[c]` | q10 · matched / matched |

The ordinary div (q3) had the disjoint document form (q10) as its additional check. The explicitly closed table/template (q9) and the disjoint document form each had q3. All three histories matched on both revisions. [Registration](plan.json)

## Recovery across nesting depths

The strict predicate covers depths 1 through 16 of the same template/div pattern, with unwind 32 and an array bound of 96. It requires the complete single-child chain, an empty innermost div, exactly head followed by an empty body, and one diagnostic per pair. Direct JVM calls returned true at depths 1 and 8 on both revisions. At 16, the parent returned false and the landed revision returned true. The parent therefore has a concrete counterexample to the range property.

On both revisions the strict checker stopped when jsoup’s `ParseErrorList` constructor called `java.util.ArrayList(int)` at line 16. The checker lacks a model for that JDK constructor under strict gap handling. The landed property over the full range remains open at this operation, as does recovery over other nesting histories. [Parent strict receipt and JVM readbacks](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8/native-parent.json) · [Landed strict receipt and JVM readbacks](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8/native-fix.json)

## Ownership oracle

The HTML parsing rule allows the stored form pointer to associate a disjoint input in an ordinary document. Association through that pointer requires a null fragment context and a parser outside template contents. The conforming lists in the three histories are therefore `o=[c]` in the ordinary document (q10), `o=[c] i=[b]` with an intervening template (q11), and `o=[]` in the ordinary div fragment (q12). jsoup’s landed form-insertion code checks template context when setting the pointer. The separate control-insertion code still consults an existing pointer. [HTML Standard change](https://github.com/whatwg/html/commit/9ed7f27762e6e34622bcca9ebc93cedd1c996e99) · [Landed insertion code](https://github.com/jhy/jsoup/blob/1eb02ea3948ea7bc2aaac4019f615736f266828f/src/main/java/org/jsoup/parser/HtmlTreeBuilder.java#L443-L468)

## Evidence behind the comparison

The root module `org.jsoup:jsoup:1.24.1-SNAPSHOT` supplied the first JAR on each classpath. Both classpaths placed `com.google.re2j:re2j:1.8` second. The input lock identifies both source trees by Git object ID. The setup left the commit signatures unchecked because the signing key was absent from the batch’s verification keyring. The compile, observation and checker roles use the locked Eclipse Adoptium build `21.0.13+9-LTS`. [Input lock](../../../../../setups/pr-jsoup-2615-cc9e90192da1/input-lock.json) · [Ordered deployment](original-deployment.json) · [Offline readiness receipt](../../../../../readiness/receipts/acac9f076c1a663c3f46aac3eda095c7add1f4dfb1921af7db2ee1dc6e5feb84.json)

The pinned release note describes EOF recovery and form handling. In setup, the parent’s 288 `HtmlParserTest` tests and the landed revision’s 294 passed. Running the landed test class against the parent yielded six failures, one per added regression. The caller adds exact nested IDs, text order, control identity, disjoint ownership and the diagnostic counts on both revisions. [Pinned release note](https://github.com/jhy/jsoup/blob/1eb02ea3948ea7bc2aaac4019f615736f266828f/CHANGES.md) · [Test changes](https://github.com/jhy/jsoup/commit/1eb02ea3948ea7bc2aaac4019f615736f266828f) · [Setup job receipt](../../../../../results/2026/12/03/20261203-224225-pr-jsoup-2615-cc9e90-pr-2615-landed-tests-02ae750c/result.json) · [Test counts and transplant](../../../../../results/2026/12/03/20261203-224225-pr-jsoup-2615-cc9e90-pr-2615-landed-tests-02ae750c/changes.diff)

## Earlier fixtures

The in-memory parse, `expectFirst` and compact DOM serialization follow #2616 at its parent `1eb02ea3948ea7bc2aaac4019f615736f266828f`, which is this comparison’s landed revision. The indexed child walk and reversal of two labelled start tags follow #2630 at `37aea49902972cec9a53dc2c65023729f1c3715b`. This caller adds attached template and div receivers, checks the shell through the existing html element, and reads errors and form membership from the public API. #2595 supplied a parser source match only. [#2616 caller](../../2616/1eb02ea3948ea7bc2aaac4019f615736f266828f-fcdb20f8f059b86a3ce1fc39bd93c8eed5e8893e/public/caller/PublicCaller.java) · [#2630 caller](../../2630/093e2f58492c531667e551e8793513a41b22443e-37aea49902972cec9a53dc2c65023729f1c3715b/public/caller/PublicCaller.java) · [#2595 review](../../2595/e333f6b60e216f31869aaad99e7146ee41dbae7b-444c5a5d9ebf958aa5e834841455bf74384b9297/review.md) · [This comparison’s caller](public/caller/PublicCaller.java)

## Verification attempts

The first job read q1–q5 on the parent, then stopped at the class-origin check for q6. This EOF history calls `Parser.parseInput` directly, so the `org.jsoup.Jsoup` facade did not load. The retry checks `org.jsoup.parser.Parser` and `org.jsoup.parser.HtmlTreeBuilder` from the first JAR on both classpaths. It keeps the same caller bytes, inputs, predictions and controls. [Five readbacks before the stop](first-stops/20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee.json) · [First execution receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee/execution.json) · [Job history](../../../../../batches/pr-jsoup-2615-cc9e90192da1-proof.json)

The second job recorded all 24 original-JVM readbacks and both strict attempts. Its application change-plan step stopped when Python imported a different repository module named `measure.py`. The case adapter now opens the intended worker by path. [Second execution receipt](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8/execution.json) · [Collected adapter error](first-stops/20261203-224225-pr-jsoup-2615-cc9e90-review-35c7e4f8.log)

The third job qualified all twelve registered pairs through the application change plan. The independent caller and change-plan replays agree on both original classpaths. The two remaining-defect predictions establish the observed extra associations on those histories. [Paired claims and qualification receipts](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/change-plan/result.json) · [Final execution](runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/execution.json)

## First publication attempt

Before collection, the scheduler reported an eligible job with a null reason. Rendering that state stopped in `project_pr.public_reason` when the publisher passed the null value to its diagnostic formatter. The attempt record identifies the worker revision, queue state, operation, and exception. [Publication attempt](publication-attempts/queued.json)
