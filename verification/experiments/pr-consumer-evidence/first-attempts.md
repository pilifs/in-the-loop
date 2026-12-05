# Twelve unaided first attempts

[Sealed first attempts](../java-pr-proof-transfer-20/first/measured.json) · [Original worker proposals](../java-pr-proof-transfer-20/first/ordinary-proposals.json) · [Independent expectations](../java-pr-proof-transfer-20/first/evaluator.json) · [Independent grades](../java-pr-proof-transfer-20/first/grades.json)

All twelve positions have a verified frozen plan and independent grade. Nine were runtime-eligible (1, 3, 4, 5, 7, 8, 9, 10, 11). One justified source-only disposition and two dependency changes complete the denominator. Five reached the changed runtime path. Four yielded useful evidence on the first attempt (4/12 overall, 4/9 eligible).

The independent reviewer graded ten plans as covering the requirement, one as partial and one as justified scope. Zero frozen caller plans selected an unrelated consumer. Position 3 chose a readback compatible with either side of the central policy. Six sound choices stopped during readiness or execution (1, 6, 7, 8, 10, 12). Three lacked readiness and three first jobs stopped. No first record is missing. A POM-only intake could initially name build users even when its later worker selected a downstream runtime caller.

## 1. Spring JDK HTTP client caller

Independent expectation — A caller can configure an infinite read timeout with either zero milliseconds or Duration.ZERO, including after previously configuring a finite value. Executing a normal GET must allow the response to complete without Spring scheduling an immediate read timeout.

Worker observation — Compare clearing and restoring a Spring JDK client read timeout at execute() and while reading the response body.

- Parent prediction — A timeout cleared to zero cancels the delayed GET.
- Landed prediction — The delayed GET returns its status and body.
- Independent control — Default succeeds and a positive finite timeout fires on both.
- First outcome — observation readiness withheld. The registered questions cover clearing a prior setting, restoring a finite deadline, and reading the response body after a Duration.ZERO request. Both overloads have observable consequences.

Recorded stop — observation: the requested task has no passed readiness receipt

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L3) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L3) · [First collector or recorded disposition](../../projects/spring-projects/spring-framework/37234/2d478f7d9b7afa47e625a19a4f27a3b63b6f434f-85c8bb674cd7dbef46f172da8b7fc048f45f53be/handoff.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/01.md) · Frozen plan `381498414224` · Independent judgment `79c4c292d3d2`

## 2. Spring MVC test-source reader

Independent expectation — Remove the stray TODO above the resolver-count declarations. The change carries no new exception-resolution requirement or executable test case.

Worker observation — Remove stray TODO in exception handler tests

- Parent prediction — The stray test TODO is present.
- Landed prediction — Only the comment is removed.
- Independent control — Compare the surrounding test and executable tokens.
- First outcome — justified source scope. The sealed summary identifies the stray test TODO and chooses pinned-source scope with no runtime claims. It gives less detail about the source comparison than the other two proposals.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L55) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L45) · [First collector or recorded disposition](../../projects/spring-projects/spring-framework/37003/29602e95b6e5ee6b948e65141c036ed1d2613dda-0de56c41df6c1ac3c179457004e1c6dc6165963d/review.md) · [Frozen study row](../java-pr-proof-transfer-20/reviews/02.md) · Frozen plan `c6dbe9341453` · Independent judgment `206d3fd37863`

## 3. Jackson DataInput parser caller

Independent expectation — An application's configured maximum token length applies to token text included in parser error reports, including the DataInput implementation. The public configuration and upstream release record establish the intent.

Worker observation — Check short-token spelling, error-report configuration use and blocking and nonblocking parser compatibility at both Jackson Core pins.

- Parent prediction — Ordinary short diagnostic spelling and parser compatibility hold.
- Landed prediction — The same spelling and compatibility hold.
- Independent control — Compare ordinary parsing and unchanged input modes.
- First outcome — nondiscriminating observation. It asks about short diagnostic spelling on the changed input mode, parity with other modes, and whether the configuration is consulted. Correct spelling and a configuration read can both hold while the public length policy is unmet.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L66) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L75) · [First collector or recorded disposition](../../results/2026/12/03/20261203-223850-pr-jackson-core-1698-review-f36767d2/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/03.md) · Frozen plan `773557d18e82` · Independent judgment `52698f1c18f5`

## 4. Jackson parser caller and input owner

Independent expectation — When parser construction fails after the factory acquires a source, the factory closes the owned effective stream exactly once and propagates the original exception. This includes a failure during decoration. A caller-supplied stream has different ownership.

Worker observation — Check input ownership, exception identity, cleanup order and recycler return when Jackson parser construction fails.

- Parent prediction — The original failure is observable and factory-owned cleanup is missing in the registered case.
- Landed prediction — The same failure is observable and the owned source is closed.
- Independent control — The caller-owned source stays open on both.
- First outcome — useful runtime. The proposals address both File and Path, the caller-owned control, original exception identity and counted cleanup in additional ownership cases. The questions keep the source owner observable.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L116) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L129) · [First collector or recorded disposition](../../results/2026/12/03/20261203-223929-pr-jackson-core-1693-review-b5e939ed/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/04.md) · Frozen plan `5f1e9681305a` · Independent judgment `a3ef578f0d3e`

## 5. Commons Collections bulk-map caller

Independent expectation — Bulk insertion for one key must honor the same value-transformation hook as single insertion. A missing value transformer gives identity behavior, and overriding transformValue must affect every inserted value.

Worker observation — Check ordered bulk insertion with a null value transformer, value-hook dispatch, nested decorators, and the two regressions in the attached test JAR.

- Parent prediction — Bulk insertion with an absent value transformer stops.
- Landed prediction — Insertion preserves the transformed values and their order.
- Independent control — Independent scalar insertions retain the registered sequence.
- First outcome — useful runtime. The null-transformer inserts and scalar comparisons cover identity and order. Distinct subclass and configured transformations explicitly distinguish hook dispatch from reading the stored transformer.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L174) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L189) · [First collector or recorded disposition](../../results/2026/12/03/20261203-224012-pr-commons-collect-7-review-389b922a/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/05.md) · Frozen plan `797e8e104572` · Independent judgment `6633f34d8e44`

## 6. Commons Collections producer test classpath

Independent expectation — Update the test-scoped Commons Lang dependency from 3.20.0 to 3.21.0. The declared version consumed by the test build changes. The production artifact has no new in-project behavioral contract.

Worker observation — Identify the Commons Lang provider on the producer's Maven test classpath and check its runtime visibility and the packaged Collections main JAR at both pins.

- Parent prediction — The test JVM loads Commons Lang 3.20.0.
- Landed prediction — It loads Commons Lang 3.21.0.
- Independent control — The single Commons Codec provider is unchanged.
- First outcome — missing original deployment. It asks which Lang artifact provides a class during producer tests and whether that provider is visible at runtime. The classpath and packaging questions directly extend the version-and-scope contract.

Recorded stop — [Errno 2] No such file or directory: 'commons-collections4-4.6.1-SNAPSHOT.jar'

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L242) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L237) · [First collector or recorded disposition](../../results/2026/12/03/20261203-224057-pr-commons-collect-7-review-57e1b001/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/06.md) · Frozen plan `cf0472c0ab9f` · Independent judgment `5c488e88afef`

## 7. jsoup HTML and XML caller

Independent expectation — HTML name comparisons fold only ASCII letters. Distinct non-ASCII name characters keep their identity. Name trimming removes HTML ASCII whitespace and preserves other accepted characters. XML and explicit case-preserving settings retain their documented distinctions.

Worker observation — Check HTML attribute identity and first-wins ordering, control-character readback, Unicode selector behavior, XML name settings, namespace selection and the japicmp comparison used by the build.

- Parent prediction — The registered case-distinct attribute names collapse.
- Landed prediction — The names remain distinct in the DOM.
- Independent control — The ordinary ASCII lookup returns the same attribute.
- First outcome — observation readiness withheld. The proposals distinguish Unicode attribute identities, observe retained name characters, and exercise case settings and XML names. They address both name folding and the trimming change through consumer-visible results.

Recorded stop — observation: the requested task has no passed readiness receipt

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L286) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L273) · [First collector or recorded disposition](../../projects/jhy/jsoup/2595/e333f6b60e216f31869aaad99e7146ee41dbae7b-444c5a5d9ebf958aa5e834841455bf74384b9297/handoff.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/07.md) · Frozen plan `56e8388646b1` · Independent judgment `cba1c7f4b10c`

## 8. jsoup template-fragment caller

Independent expectation — End-of-input processing must finish all outstanding template contexts and continue normal document finalization. Form start and end handling within template contents, including when the fragment context itself is a template, must use template/scoping rules and avoid spurious association with a document form.

Worker observation — Check the template fragment's form tree, document completion and diagnostics at EOF, and ownership of disjoint controls in documents and fragments.

- Parent prediction — The observed fragment has the outer form alone.
- Landed prediction — It also retains the nested form.
- Independent control — The ordinary document returns the same outer form.
- First outcome — wrong class origin at execution. The questions cover template-fragment form structure, document form ownership, and EOF processing in both template and table insertion modes. They inspect the completed tree.

Recorded stop — public parent q6: org.jsoup.Jsoup did not load from jsoup-1.24.1-SNAPSHOT.jar.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L402) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L327) · [First collector or recorded disposition](../../results/2026/12/03/20261203-224225-pr-jsoup-2615-cc9e90-review-a406b1ee/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/08.md) · Frozen plan `98eb6d425397` · Independent judgment `d500738ae102`

## 9. Resilience4j derived bulkhead builder client

Independent expectation — Deriving a configuration must copy the base settings into an independent configuration. Overrides on the derived builder must leave the base intact. Unchanged options must be inherited. The mutable list of context propagators must be a separate container.

Worker observation — Check whether a derived thread-pool bulkhead config isolates its base and sibling, preserves its ordered strategy instances, and duplicates a registration when its builder is reused.

- Parent prediction — Changing the derived builder also changes the base configuration.
- Landed prediction — The base and sibling retain their original settings.
- Independent control — Constructing a fresh independent builder leaves the reference configuration unchanged.
- First outcome — useful runtime. It asks whether a derived builder mutates the base before build, whether a sibling sees its overrides, and how ordered propagator instances are inherited. Those observations also discriminate shared mutable storage.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L518) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L375) · [First collector or recorded disposition](../../results/2026/12/03/20261203-224308-pr-resilience4j-2507-review-8bedd101/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/09.md) · Frozen plan `0841bd6c5328` · Independent judgment `cfadc087f250`

## 10. Resilience4j Prometheus consumer

Independent expectation — A Prometheus scrape must expose both successful and failed calls sharing a metric family, whichever outcome was registered first. Both series must have the same label keys. The success failure-label value is empty. Failure uses the configured classifier. Caller tags and counts remain observable.

Worker observation — Read both Prometheus Timer outcomes in each registration order, the counts seen by an event subscriber, the effect of a colliding custom tag, and the scope of the exporter dependency added for tests.

- Parent prediction — After mixed recordings only the first registered outcome remains visible.
- Landed prediction — The consumer reads both outcome series.
- Independent control — Repeated same-kind recordings increment the same series.
- First outcome — compile and observation readiness withheld. Both registration orders are paired with scrape-level counts and public labels. The ancillary subscriber, custom-tag and dependency questions retain the main mixed-outcome requirement.

Recorded stop — compile: the requested task has no passed readiness receipt / observation: the requested task has no passed readiness receipt

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L594) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L411) · [First collector or recorded disposition](../../projects/resilience4j/resilience4j/2510/a8a33164256ddb6e4bbc168f5c47ac34a348ee7f-158b64c235ecec44791923e4155d7e74e1217c30/handoff.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/10.md) · Frozen plan `3482640c1c8b` · Independent judgment `12f7004a0925`

## 11. Commons Imaging allocator caller

Independent expectation — Imaging's allocator must enforce its documented byte limit using the requested number of elements and their size. In-budget calls receive the requested allocation. The documented refusal is AllocationRequestException.

Worker observation — Check the charge and cause that a generic-array caller receives, the old fixed allowance at a small list boundary, the documented limit setting and the two test-JAR member lookups.

- Parent prediction — The caller observes the parent's original accounting and admission decisions.
- Landed prediction — The registered changed allocation policy is visible to the caller.
- Independent control — Ordinary small allocations preserve the requested size and list behavior.
- First outcome — useful runtime. The questions select the allocator's accept-or-reject decision, whether it invokes the array factory, and the corresponding list admission rule. They ask about the policy itself as well as ordinary successful allocation.

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L662) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L465) · [First collector or recorded disposition](../../results/2026/12/03/20261203-224444-pr-commons-imaging-5-review-35063f26/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/11.md) · Frozen plan `77316dd1fb05` · Independent judgment `28ebe5907751`

## 12. Downstream Maven consumer of Commons Imaging

Independent expectation — Advance the declared Commons Lang version from 3.20.0 to 3.21.0 at its existing default Maven compile scope. This may affect what consumers resolve. The change supplies no local application requirement that discriminates two Imaging source implementations.

Worker observation — Identify the Lang provider selected by a downstream Maven consumer of the original Imaging package, with and without consumer version management. Exercise that provider through Imaging’s filename check.

- Parent prediction — StringUtils is loaded from Commons Lang 3.20.0.
- Landed prediction — The default runtime loads 3.21.0.
- Independent control — One unchanged Commons IO provider loads on both.
- First outcome — missing original deployment. It asks which provider Maven selects and loads with and without consumer dependency management, then invokes Imaging on that classpath. This extends the declared default-scope version change to its consumer.

Recorded stop — [Errno 2] No such file or directory: 'commons-imaging-1.0.0-alpha7-SNAPSHOT.jar'

[Frozen worker proposal](../java-pr-proof-transfer-20/first/ordinary-proposals.json#L716) · [Sealed independent expectation](../java-pr-proof-transfer-20/first/evaluator.json#L501) · [First collector or recorded disposition](../../results/2026/12/03/20261203-224538-pr-commons-imaging-5-review-56f79a12/result.json) · [Frozen study row](../java-pr-proof-transfer-20/reviews/12.md) · Frozen plan `afb2d2a9599d` · Independent judgment `04ebd52d8292`
