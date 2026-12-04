# Proof Workflow review

Check short-token spelling, error-report configuration use and blocking and nonblocking parser compatibility at both Jackson Core pins.

**Primary intent — covered.** The paired checks cover the registered caller histories. The strict spelling question ranges over three distinct lowercase ASCII letters. The configured-prefix regression covers its five blocking modes at limit 256. Other limits, token alphabets and feed schedules remain open.

The landed `errorTokenLengthBoundedInAllModes` test passed in five blocking parser modes. It checked the first 256 source characters in order followed by three literal periods. [Named Surefire results](upstream-tests.json) · [Caller results and proof limits](evidence-notes.md)

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 51eb4657b141 (2.18.11-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 6fed3c72d9e3 (receipt 6092cf345d1c). [Setup receipt](../../../../../readiness/receipts/dfb77acf7b3f5e153039eee99d5e4171e2b9e294e6a14c9a6e94a1c3ba2cd328.json)

**Parent `e7acd64cc99b`.** The original JVM observation was `{"return": "START_ARRAY,JsonParseException(ooak)"}`.

**Landed revision `211cf2c5d91a`.** The original JVM observation was `{"return": "START_ARRAY,JsonParseException(oak)"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/e7acd64cc99bd346704423dc2bfea1ab0a08ddff...211cf2c5d91abbec38067f37efc1363cd4e88ee3) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1698) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return START_ARRAY, then throw JsonParseException. The quoted token changes from ooak to oak.

Read [oak] via DataInput as above.

The input spells three distinct letters in that order. The landed short-token regression asks for the original spelling.

Falsifier — Either pin returns a value, throws at another call, or quotes a different token.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/126a8a6c4e46cf3217b15324fc6db4823520923b95cb546fba57c84037e96247.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(ooak)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(oak)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Variation · q2

Same token and exception in order. Quoted text changes from kkao to kao.

Reverse only the token spelling to [kao]. Keep its length, brackets, limit, overload and calls fixed.

Reversing the same three source letters changes which one comes first.

Falsifier — Either result still refers to oak, loses a letter, or differs from the specified trace.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/d0b2164ad40ae80964277c782697d9427ecae7fe3c64302a7ad4998236333cd5.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(kkao)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(kao)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Control · q3

Both pins, DataInput: START_ARRAY, VALUE_TRUE, END_ARRAY, null. Async: START_ARRAY, NOT_AVAILABLE, VALUE_TRUE, END_ARRAY, null.

Read [true] through DataInput, then read it afresh using the two feeds in EW-1 below.

The array contains one JSON literal. The first async feed ends partway through that literal.

Falsifier — Wrong token order, a premature value or EOF, or an extra event.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/4f6119225eb1cadc7321683ac21467ef7a6b4e452a22dc6cef82777e81b8e7e9.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "DataInput=START_ARRAY,VALUE_TRUE,END_ARRAY,null / async=START_ARRAY,NOT_AVAILABLE,VALUE_TRUE,END_ARRAY,null"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "DataInput=START_ARRAY,VALUE_TRUE,END_ARRAY,null / async=START_ARRAY,NOT_AVAILABLE,VALUE_TRUE,END_ARRAY,null"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Challenge · q4

Each call sequence gives START_ARRAY, then JsonParseException quoting oak, on both pins. The fix agrees with Q1 on the three input types.

Keep Q1’s document and configuration. Read it first via createParser(new StringReader(doc)), then via createParser(new ByteArrayInputStream(utf8)).

For these ASCII bytes UTF-8 decoding gives exactly the three Java characters the Reader sees.

Falsifier — A backend reports a different spelling or accepts the label.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/6ab20a5fa1d311e92291d115de1db1a932461d17dea964639d726f0d492d1f2f.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "Reader=START_ARRAY,JsonParseException(oak) / InputStream=START_ARRAY,JsonParseException(oak)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "Reader=START_ARRAY,JsonParseException(oak) / InputStream=START_ARRAY,JsonParseException(oak)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Challenge · q5

Preserve Q1’s spelling on each pin. Getter reads in that call change from 0 to 1.

Repeat Q1 with a caller-owned ErrorReportConfiguration subclass constructed with super(256, 500). Its getter increments a counter then returns super.getMaxErrorTokenLength(). Take the counter delta around the second nextToken() only.

The caller supplies the same policy values and can independently observe a read of its own configuration. The count is a prediction about these revisions.

Falsifier — The landed call misses the supplied configuration, the per-pin count differs, or observing the getter changes the diagnostic.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/0bcd82eafdd501bc203fbd6c7c4b8c020979fda9a1271f786d42b671de83c640.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(ooak),getterDelta=0"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(oak),getterDelta=1"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Remaining defect · q6

Predict EOFException from the first nextToken() on the four-byte input on both pins. With the space, both return VALUE_TRUE, then null.

Read the valid root literal true through DataInput, ending immediately after e. Compare a fresh DataInput over the same bytes plus one ASCII space.

RFC 8259 permits zero trailing whitespace. An ordinary end of input should deliver the completed value.

Falsifier — The first call returns or throws anything other than EOFException on the four-byte source, or the space control differs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/46eeb24ab0afc105d3514aed3844be8adf0bbdc5f55bc8df0cce195f669bd220.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true=EOFException@nextToken1 / true+space=VALUE_TRUE,null"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "true=EOFException@nextToken1 / true+space=VALUE_TRUE,null"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Remaining defect · q7

On both pins each returns START_ARRAY, then throws JsonParseException. Predict the Reader quotes trué. The async token contains t,r,u,U+FFC3,U+FFA9, in that order.

Use EW-1’s nonblocking byte-array parser with UTF-8 [trué] (U+00E9). Feed the whole array once and call endOfInput(). Compare a fresh StringReader over the same text.

Decoding the same UTF-8 text yields one U+00E9. The public exception exposes the resulting Java characters independently of how a terminal renders them.

Falsifier — Async quotes trué, emits a different sequence, or either parser produces a different event trace.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/8d627585af813effc580d4b8a872aff0be5af93e9229bb547b32c31495259dcd.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "async=START_ARRAY,JsonParseException(U+0074 U+0072 U+0075 U+FFC3 U+FFA9) / Reader=START_ARRAY,JsonParseException(U+0074 U+0072 U+0075 U+00E9)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "async=START_ARRAY,JsonParseException(U+0074 U+0072 U+0075 U+FFC3 U+FFA9) / Reader=START_ARRAY,JsonParseException(U+0074 U+0072 U+0075 U+00E9)"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Supplemental readback · q5-readings

The parent counter stays at 0. The landed counter goes from 0 to 1 during that call.

Repeat Q5 in a fresh JVM and record the two caller-owned counter values around the second nextToken() on [oak].

A new counter starts at zero. Reading its integer field never calls the configuration getter. Q5 independently checks the interval delta and uninstrumented Q1 checks the spelling.

Falsifier — A different starting count, ending count, diagnostic, or order of events.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/receipts/ec34ad36119ec937b06f2c86b777465bdb318cad2cbf93de886ad750a262c76e.json) · [Change plan](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(ooak),before=0,after=0,getterDelta=0"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)
- **fix** · finite original JVM · matched. {"return": "START_ARRAY,JsonParseException(oak),before=0,after=1,getterDelta=1"} [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/observations.json)

### Formal obligation · three-letter-spelling

The caller sees START_ARRAY and then JsonParseException quoting exactly the three original letters. Apply the same predicate independently to both revisions.

All 15,600 ordered triples of distinct lowercase ASCII letters. For each, pass [abc] with those three letters to a fresh DataInput parser at limit 256. The strict attempt uses unwind 32 and array bound 96.

The three-character source word determines the entire quoted spelling in order. Q3 checks the parser on a valid literal. Direct JVM controls instantiate oak, kao and xyz.

Falsifier — An in-domain word with a different token trace or quoted spelling on the original JVM.

Independent control — q3

- **parent** · finite original JVM · refuted by original JVM. 3 direct predicate readbacks. Violating input(s) 14 0 10, 10 0 14, 23 24 25. The strict checker remains open at `outside the fragment: arraycopy of summarized array cells`. [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 3 direct predicate readbacks. The strict checker remains open at `outside the fragment: arraycopy of summarized array cells`. [Evidence](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/native-fix.json)

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property three-letter-spelling.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 509.4 minutes after submission.

[Change-plan attempt 20261203-223850-pr-jackson-core-1698-review-f36767d2](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/change-plan/result.json)

[`20261203-223850-pr-jackson-core-1698-review-f36767d2` job specification](../../../../../jobs/2026/12/03/20261203-223850-pr-jackson-core-1698-review-f36767d2.json)

[Execution record and original classpath](runs/20261203-223850-pr-jackson-core-1698-review-f36767d2/execution.json)

Q3 and Q7 adapt the byte-array feeder history from example 365 at f1b075ed02b11a95554d285ab1452ba5d3a1c5b5. Each observation uses this comparison’s own JARs.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
