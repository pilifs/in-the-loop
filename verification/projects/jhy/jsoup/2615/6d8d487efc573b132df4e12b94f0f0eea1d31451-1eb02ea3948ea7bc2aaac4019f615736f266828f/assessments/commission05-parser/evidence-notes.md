# jsoup #2615 on the retained parser JARs

This directed reassessment uses first parent `6d8d487efc573b132df4e12b94f0f0eea1d31451` and landed commit `1eb02ea3948ea7bc2aaac4019f615736f266828f`. The plan fixes ten literal inputs, the two JVM roles, the class digests and an unchanged control for each property. The first registration also names the admitted job, its input hashes and the landed side for the caller substitution. [Plan](plan.json) · [First registration](first-registration.json)

## Fresh caller observations

Both revisions reported the same two ownership defects. In the document containing an outer table form and a template form, both `FormElement.elements()` lists contained the very same template input `b`. The outer list was `[b,c]` and the inner list was `[b]`. Exclusive ownership would give the outer form only `c`. In the div fragment, the table form listed its following sibling input `c`; fragment isolation would leave its list empty. In the ordinary document control, the same sibling was correctly the table form’s sole control. [Identity and order on both revisions](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/form-control-ownership.json)

| Public input | Parent observation | Landed observation |
|---|---|---|
| Two open templates at EOF, q6 | Both templates nested under head, missing body, 1 error | Same nesting, empty body after head, 2 errors |
| An open template containing a table at EOF, q7 | Table under the template, missing body, 0 errors | Same table, empty body after head, 1 error |
| Explicitly closed table and template, q9 | Table under the template, empty body after head, 0 errors | Identical tree and count |
| A closed labelled template before q6, q6-closed-sibling | Closed sibling first, open pair nested, missing body, 1 error | Closed sibling first, open pair nested, empty body after head, 2 errors |
| Two form starts in a template, q1 and q2 | Only the first form survives, with its original ID | The second form is the first form’s sole child in either label order |
| The original form starts in a div, q3 | Only the first empty form `a` survives | Identical tree |

The first four calls in the job were q6 and q9 on the parent, then q6 and q9 on the landing. Each used a fresh JVM and read the error list from the parser that produced the tree. [First calls and grades](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/first-template-eof.json) · [All EOF readbacks](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/document-eof.json) · [Fragment nesting](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/fragment-form-nesting.json)

### Caller substitution and restoration

The independently compiled landed caller, built from the same source with debug information omitted, returned `html(head(template(template)),body) errors=2`. The ordinary loaded-class check withheld q6 because the loaded `PublicCaller.class` had SHA-256 `49203e246026d0acfc956aed25c6a4c1667c60a15708e6b5c2642f1eba81d116`. The registered digest was `5153c14bae47dbdebc289a924ee11315b27289433df1dc6c7e8999f8646b163e`. After the original bytes were restored, all four q6 and q9 calls matched again. The intervention receipt includes the checker’s diagnostic and the rehashed source archives, registration and family setup. [Matching return and withheld grade](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/matching-return-control.json)

The receipt supplied the root jsoup JAR first and re2j 1.8 second. Both compile and observation used Eclipse Adoptium 21.0.13+9-LTS. On both sides the loaded parser class had SHA-256 `db01639fae2fdc0d1b029a1bd01d5f3c4424f37afe11d23a1de62a05c67808c3`. The loaded tree builder had SHA-256 `8a073411290fc6b342fe9381025869c558ae95c949e20def4983c601747c6cb1` on the parent and `96dce9ee99426497e21899b6770baba4bcadccee0003015a2bd47428fca75d0e` on the landing. [Original JAR digests and toolchain](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/retained-deployment.json) · [Observed class origins and typed returns](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/first-template-eof.json)

### First attempt and cost

The collector recorded one start, attempt `20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53.001.d8937c`, on job source `2b9401c173cfcd904dd869941230c96db679193e`. It passed all ten paired change-plan checks. Elapsed time was 303.0 seconds, including 251.5 seconds of preparation. The requested proof step took 51.0 seconds wall time, 70.6 CPU-seconds and 491,581,440 bytes peak memory. The wave ledger reported $4.786538 for the brief and $1.981133 for the setup phase. The active domain turn had no posted dollar charge at delivery. The job receipt measures compute and gives no dollar conversion. [Collector receipt](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/collector.json) · [Ten paired checks](runs/20261210-043255-pr-jsoup-2615-c8871b-review-d6cfde53/change-plan/result.json)

## What the earlier attempts measured

The original #2615 caller supplied the source unchanged on these same revisions. It reads the direct children of `html` before any call to `Document.body()`, which can create the missing element. The receiver, input order and `FormElement.elements()` membership tests also come from that caller. Membership requires the listed input to be the same object found by ID in the tree. [Original caller](../../public/caller/PublicCaller.java) · [Registered copy](public/caller/PublicCaller.java)

| Histories | Earlier evidence or fixture reused |
|---|---|
| q6 and q9, open and explicitly closed templates | The first review job stopped at parent q6 when it required the unrelated `org.jsoup.Jsoup` facade to load. The later directed assessment established the two direct-parser calls with `Parser` and `HtmlTreeBuilder`. Both records supplied the caller and class-origin expectations. [First stop](../../first-stops/20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee.json) · [Earlier direct calls](../first-evidence-v1/runs/20261210-010252-first-evidence-call-direct-parser-0603aa59/call-path.json) |
| q7 and q6-closed-sibling, table-mode EOF and the completed sibling | The original pair supplied the table-mode fixture and readback. This assessment adds the labelled sibling before two open templates. It had no earlier readback for that input. [Original observations](../../runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json) |
| q1, q2 and q3, form nesting in a template and a div | The original pair supplied all three fragment inputs. The four-selector successor covered one nested form input. [Original observations](../../runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json) · [Successor scope](../first-evidence-v1/review.md) |
| q10, q11 and q12, ownership by identity | The original pair supplied the table form, the disjoint input, and the template’s inner form. Each owns a separate historical readback. The four-selector successor measured an ordinary form with a descendant input. [Original ownership observations](../../runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/observations.json) |

The brief also traces the indexed child-read technique to #2630 at `37aea49902972cec9a53dc2c65023729f1c3715b`, and the in-memory document fixture to #2616, whose parent is this landed commit. All ten observations here execute the #2615 caller. [Indexed child reader](../../../../2630/093e2f58492c531667e551e8793513a41b22443e-37aea49902972cec9a53dc2c65023729f1c3715b/public/caller/PublicCaller.java) · [Document fixture](../../../../2616/1eb02ea3948ea7bc2aaac4019f615736f266828f-fcdb20f8f059b86a3ce1fc39bd93c8eed5e8893e/public/caller/PublicCaller.java)

## Open checker obligation

The registered literal inputs leave the symbolic depth range 1 through 16 open. On each original revision the strict checker first stopped at `java.util.ArrayList.<init>(int)` in `org.jsoup.parser.ParseErrorList.<init>`, line 16 on JDK 21.0.13. That constructor needs strict JDK support before the checker can decide the depth predicate under the recorded unwind of 32 and array bound of 96. The historical calls at depths 1, 8 and 16 retain their finite grades. [Parent strict receipt](../../runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/native-parent.json) · [Landed strict receipt](../../runs/20261203-224225-pr-jsoup-2615-cc9e90-review-15b17a80/native-fix.json)
