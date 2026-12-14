# Spring Data Elasticsearch · Query identity, sort paths and document mapping

**10 merged pull requests · 43 claims · spring-projects/spring-data-elasticsearch**

## Objective

Follow a Java field through hashing, query conversion, index mapping and document readback. In particular, distinguish translating a mapped field from deleting the unmapped suffix that selects a subfield. Read the generated query or mapping in memory. These cases make no claim about a running Elasticsearch cluster.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **D01** | [#2859](https://github.com/spring-projects/spring-data-elasticsearch/pull/2859) | Find a field by value in a query cache |
| **D02** | [#3002](https://github.com/spring-projects/spring-data-elasticsearch/pull/3002) | Keep latitude and longitude independently parseable |
| **D03** | [#3088](https://github.com/spring-projects/spring-data-elasticsearch/pull/3088) | Retain both distinct alternatives in a criteria group |
| **D04** | [#3172](https://github.com/spring-projects/spring-data-elasticsearch/pull/3172) | Reuse a criteria hash without making equal keys diverge |
| **D05** | [#3074](https://github.com/spring-projects/spring-data-elasticsearch/pull/3074) | Map both segments of a nested sort key |
| **D06** | [#3082](https://github.com/spring-projects/spring-data-elasticsearch/pull/3082) | Preserve an index-only suffix on a mapped sort |
| **D07** | [#3206](https://github.com/spring-projects/spring-data-elasticsearch/pull/3206) | Build an update referencing a stored script by name |
| **D08** | [#3337](https://github.com/spring-projects/spring-data-elasticsearch/pull/3337) | Preserve adjacent nanosecond timestamps |
| **D09** | [#2975](https://github.com/spring-projects/spring-data-elasticsearch/pull/2975) | Exclude a multi-field’s stored name while retaining its index mapping |
| **D10** | [#3023](https://github.com/spring-projects/spring-data-elasticsearch/pull/3023) | Read a scripted field through its declared alias |

## Setup and shared fixtures

No dedicated Spring Data Elasticsearch profile was present in the reviewed checkout. Resolve the root Maven build, parent POM, Spring Data Commons and client libraries at each pair. Record immutable dependency identities for snapshots. A missing historical snapshot is a setup stop for the affected case. Keep the query, conversion and document fixtures local.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1** · Build each branch and field afresh. Record the ordered criteria chain, membership, equality and hash calls on a complete receiver. Keep counters local to a row.

**EW-2 and EW-3** · Initialize `SimpleElasticsearchMappingContext` and `MappingElasticsearchConverter` per pin. For both sort changes use a single Book and Author model with mapped names, a fresh query and an ordered sort reader. The document case shares only converter initialization and adds an independent fields map.

**EW-4** · Reuse field constructors across query-key and criteria histories. Keep the stored-script builder independent. A script name has no field-identity lifecycle.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## D01 · spring-projects/spring-data-elasticsearch#2859 — Find a field by value in a query cache

A separately constructed SimpleField with the same name, type and path can retrieve an entry keyed by the first instance.

**Merged [#2859](https://github.com/spring-projects/spring-data-elasticsearch/pull/2859)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401...205d74b6dbdfc640c212d3421ef31bf47e278401) · [Routing](#comparison-index)

Parent `7a8a9a15f12a43ebf28a40f2ec389cb6350ad401` → landed `205d74b6dbdfc640c212d3421ef31bf47e278401`

**Public scenario.** Create two distinct `SimpleField("name")` objects. On each call `setFieldType(FieldType.Keyword)` and `setPath("authors")`. Read both directions of `equals`, then both hash codes. Build a fresh `HashMap` for each history and insert only after all setters have returned.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D01.1 · Intent | Compare the two descriptors. | Both directions give false → both give true with equal hash codes. | The same name, type and object path select the same query field. Equal keys must share a hash. | Asymmetric comparison or a merged pair with different hashes or unequal fields. |
| D01.2 · Variation | Change only the second path to `editors`. | False both ways on both revisions. | Two nested objects may have identically named properties. | An equality result that ignores the enclosing path. |
| D01.3 · Control | Compare each object with itself, then with null. | Each returns true, then false on both. | Java equality is reflexive and excludes null. | Either check returns the opposite boolean. |
| D01.4 · Challenge | Put `(first,7)` in the map. Get with the second instance, put `(second,9)`, then read size and the value under the first. | Parent reads null, then size 2 and value 7. Merge reads 7, then size 1 and value 9. | A second write through an equivalent key replaces the existing value. | Equality succeeds but the lookup misses or the second insertion grows the merged map. |

**Evidence and limits.** Issue #2858 reports identity-based comparison in Criteria. The landed patch changes SimpleField alone and adds no test. Equal `toString()` output says nothing about substituting the second key.

**Technical notes.** Use `core.query.SimpleField` and `annotations.FieldType`. The map probe keeps keys unchanged while resident. The root POM declares `spring-data-elasticsearch` 5.3.0-SNAPSHOT, Spring Data Commons 3.3.0-SNAPSHOT and `elasticsearch-java` 8.12.2.

**Earlier work and fixture.** EW-4 adds distinct field objects as keys in a real map. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/7a8a9a15f12a43ebf28a40f2ec389cb6350ad401/src/main/java/org/springframework/data/elasticsearch/core/query/SimpleField.java) · [SimpleField.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/205d74b6dbdfc640c212d3421ef31bf47e278401/src/main/java/org/springframework/data/elasticsearch/core/query/SimpleField.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/205d74b6dbdfc640c212d3421ef31bf47e278401/pom.xml) · [Related #2858](https://github.com/spring-projects/spring-data-elasticsearch/issues/2858)

## D02 · spring-projects/spring-data-elasticsearch#3002 — Keep latitude and longitude independently parseable

Coordinate strings retain one comma separator even under a decimal-comma formatting locale.

**Merged [#3002](https://github.com/spring-projects/spring-data-elasticsearch/pull/3002)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85...7f5bfffc348786a80444e9e16247a9dc657693f0) · [Routing](#comparison-index)

Parent `61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85` → landed `7f5bfffc348786a80444e9e16247a9dc657693f0`

**Public scenario.** Save the default `Locale.Category.FORMAT`, set it to `Locale.GERMANY`, and call `Geohash.toLatLon("z")`. Inspect the exact text, then split on comma and parse each component with `Double.parseDouble`. Restore the original locale in a finally block. Use the identical saved context for each fresh history. Record the token count before conversion and reject an arity other than two.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D02.1 · Intent | German formatting locale and `z`. | `45,000000,135,000000` → `45.000000,135.000000`. | In the single-character grid, `z` selects the last longitude and latitude bins. Their lower edges are 135° and 45°. The public order is latitude first. | Multiple separators, switched axes or different component values on the merge. |
| D02.2 · Variation | Change only the hash to `b`. | `45,000000,-180,000000` → `45.000000,-180.000000`. | This cell has the same latitude bin and the first longitude bin. Its west edge is −180°. | A missing sign, changed latitude or locale-sensitive merged output. |
| D02.3 · Control | Change only the formatting locale from German to US for `z`. | Both yield `45.000000,135.000000`. | The existing decimal-point convention stays interoperable. | The US representation changes on either side. |
| D02.4 · Challenge | Feed the German `z` result to a consumer requiring exactly two numeric tokens, then compare values in order with `toPoint("z")`. | Four tokens rejected → two accepted, equal to `[getLat(),getLon()]` or `[45,135]`. | The consumer validates arity and numeric meaning independently of display formatting. | The merged string has two tokens but cannot reconstruct the same ordered point. |

**Evidence and limits.** Issue #3001 reports the decimal-comma ambiguity. The patch contains no regression test. These coordinates follow from the grid divisions of 360° into eight longitude cells and 180° into four latitude cells. Comparing two strings produced under one locale would miss the ambiguity.

**Technical notes.** Use `utils.geohash.Geohash` in a serialized locale fixture. No location service is involved. The root POM declares `spring-data-elasticsearch` 5.4.0-SNAPSHOT, Spring Data Commons 3.4.0-SNAPSHOT and `elasticsearch-java` 8.15.3.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/61176940cbb3c4bdbaa8ee4d932c9b55e48f8c85/src/main/java/org/springframework/data/elasticsearch/utils/geohash/Geohash.java) · [Geohash.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/7f5bfffc348786a80444e9e16247a9dc657693f0/src/main/java/org/springframework/data/elasticsearch/utils/geohash/Geohash.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/7f5bfffc348786a80444e9e16247a9dc657693f0/pom.xml) · [Related #3001](https://github.com/spring-projects/spring-data-elasticsearch/issues/3001)

## D03 · spring-projects/spring-data-elasticsearch#3088 — Retain both distinct alternatives in a criteria group

Alternatives with the same first predicate but different chained values survive insertion into an OR group.

**Merged [#3088](https://github.com/spring-projects/spring-data-elasticsearch/pull/3088)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/95059b328228c6887f934aa4f1b2bf1e9b50fdb8...0e5af905818ca852c377c0aa576e56516b713dac) · [Routing](#comparison-index)

Parent `95059b328228c6887f934aa4f1b2bf1e9b50fdb8` → landed `0e5af905818ca852c377c0aa576e56516b713dac`

**Public scenario.** Build each branch with `new Criteria("third").exists().and(new Criteria("fourth").is(v))` using the overload taking a Criteria object. Insert branches through `Criteria.or().subCriteria(a).subCriteria(b)`. Iterate `getSubCriteria()` and read each branch’s `getCriteriaChain()` field names, then the sole value of the second node’s `getQueryCriteriaEntries()` via `getValue()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D03.1 · Intent | Insert `ciao` then `hi`. | One branch `[ciao]` → two `[ciao,hi]`. Each retained chain has fields `[third,fourth]`. | Both alternatives accept distinct values. The linked set preserves first insertion order. | A missing or reordered branch, or loss of its second condition. |
| D03.2 · Variation | Reverse only insertion order. | `[hi]` → `[hi,ciao]` with the same field order per branch. | A first-wins collision keeps whichever value arrived first. Distinct alternatives must both survive on the merge. | The merged readback drops the later value or sorts the branches. |
| D03.3 · Control | Insert two separately built branches with `v=ciao`. | Both expose just `[ciao]` and the equal branches have equal hash codes. | An exact duplicate contributes no new alternative. | Both copies survive or the two equal branches hash differently. |
| D03.4 · Challenge | Build a group containing only `ciao`. Test `getSubCriteria().contains(freshHi)` then `.contains(freshCiao)`. | `[true,true]` → `[false,true]`. | A consumer must be able to distinguish membership from matching only the first predicate. | Merged membership accepts the absent alternative or rejects the independently rebuilt one. |

**Evidence and limits.** Issue #3083 and `shouldMapCorrectSubcriteria` motivate the two values. The test checks generated JSON, while these claims concern the public criteria objects before request conversion. Counting the first predicate alone cannot distinguish these alternatives.

**Technical notes.** The `core.query.Criteria` overload accepting a Criteria mutates the receiver. A string overload returns another receiver and changes the comparison. The root POM declares `spring-data-elasticsearch` 5.5.0-SNAPSHOT, Spring Data Commons 3.5.0-SNAPSHOT and `elasticsearch-java` 8.17.4.

**Earlier work and fixture.** EW-1 and EW-4 add branches differing only in their second predicate. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/95059b328228c6887f934aa4f1b2bf1e9b50fdb8/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java) · [Criteria.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/0e5af905818ca852c377c0aa576e56516b713dac/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java) · [CriteriaQueryMappingUnitTests.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/0e5af905818ca852c377c0aa576e56516b713dac/src/test/java/org/springframework/data/elasticsearch/client/elc/CriteriaQueryMappingUnitTests.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/0e5af905818ca852c377c0aa576e56516b713dac/pom.xml) · [Related #3083](https://github.com/spring-projects/spring-data-elasticsearch/issues/3083)

## D04 · spring-projects/spring-data-elasticsearch#3172 — Reuse a criteria hash without making equal keys diverge

A completed query can answer repeated hash requests without revisiting its fields. Equality and map lookup still have to describe its current state.

**Merged [#3172](https://github.com/spring-projects/spring-data-elasticsearch/pull/3172)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/9aa65560cc9e4c865c6f5ddc4d11170424917a8f...c0dd082f4e28a2cf13ee656f11036946e9d5c8bc) · [Routing](#comparison-index)

Parent `9aa65560cc9e4c865c6f5ddc4d11170424917a8f` → landed `c0dd082f4e28a2cf13ee656f11036946e9d5c8bc`

**Public scenario.** Make a `SimpleField` subclass named `CountedField` whose `hashCode()` increments a counter and returns `super.hashCode()`. Construct `new Criteria(new CountedField("a"))`, reset the counter after construction and read `hashCode()` twice. Compare observed call counts separately from key equality. Use ordinary SimpleField for the mutation check.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D04.1 · Intent | Call `hashCode()` twice on one untouched criterion after resetting the counter. | Two field hash calls → zero. Both return the same criterion hash on both reads within each run. | The caller-supplied field observes repeated evaluation directly. Reuse should avoid re-reading it. | A field invocation on a merged read, or changing hash for an unchanged criterion. |
| D04.2 · Variation | Change only the number of reads from two to five. | Five field calls → zero, with one stable result per run. | Repeated lookups require no intervening writes. | Field work grows on the merge or one result changes. |
| D04.3 · Control | Build two ordinary `new Criteria("a")` instances and a third for `b`. | Both revisions give equal hashes and equality for the pair, inequality to the third. | Same logical keys must remain interchangeable. No claim about hash collisions for unequal objects. | An equal pair with unequal hashes or an ignored field name. |
| D04.4 · Challenge | Call `.not()` on one newly built `Criteria("a")`, then store it in a fresh map with value 7. Look up with a separate `new Criteria("a").not()` and an unnegated key. | Both yield `[7,null]`. | Negation changes the query. A matching, independently made key should retrieve it. | A miss with the negated key or hit with the unnegated one. |
| D04.5 · Remaining defect | Construct `k = new Criteria(field)` with `field = new SimpleField("a")`. Call `field.setName("b")` before inserting `(k,7)` in a new map. Compare and look up with fresh `new Criteria("b")`. | Predict equal keys on both, with equal hashes and hit 7 → unequal hashes and miss. No key changes after insertion. | Criteria retains the mutable field. Equality reads its current name, but a cached hash has no notification of the external rename. | If both equal keys still hash equally and retrieve 7 on the merge, the predicted divergence is absent. |

**Evidence and limits.** Issue #3159 and `CriteriaTest` cover long chains. The merge message references #3083. The counter isolates reuse, without asserting any elapsed-time bound. The rename prediction tests a separate path that a timeout and stable repeated reads would miss.

**Technical notes.** Use `core.query.Criteria` and `SimpleField`. Keep the map empty until after mutation. Compare hashes within one JVM only. The root POM declares `spring-data-elasticsearch` 6.0.0-SNAPSHOT, Spring Data Commons 4.0.0-SNAPSHOT and `elasticsearch-java` 9.1.4. The [mutable field](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/main/java/org/springframework/data/elasticsearch/core/query/SimpleField.java) exposes `setName` and value equality.

**Earlier work and fixture.** EW-1 and EW-4 add a counting field and a rename before map insertion. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/9aa65560cc9e4c865c6f5ddc4d11170424917a8f/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java) · [Criteria.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/main/java/org/springframework/data/elasticsearch/core/query/Criteria.java) · [CriteriaTest.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/src/test/java/org/springframework/data/elasticsearch/core/query/CriteriaTest.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/c0dd082f4e28a2cf13ee656f11036946e9d5c8bc/pom.xml) · [Related #3159](https://github.com/spring-projects/spring-data-elasticsearch/issues/3159)

## D05 · spring-projects/spring-data-elasticsearch#3074 — Map both segments of a nested sort key

Converting a query replaces nested Java sort properties with the declared index field names while retaining precedence.

**Merged [#3074](https://github.com/spring-projects/spring-data-elasticsearch/pull/3074)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/35e7b45f1a988133c7b70a968ca673fc7ac233b0...42383624eadc79cdee0f564ad30c89d3eb486ae2) · [Routing](#comparison-index)

Parent `35e7b45f1a988133c7b70a968ca673fc7ac233b0` → landed `42383624eadc79cdee0f564ad30c89d3eb486ae2`

**Public scenario.** Initialize a `SimpleElasticsearchMappingContext` and a `MappingElasticsearchConverter` over it, calling `afterPropertiesSet()` on each. Map `Book.sortAuthor` to object field `sort_author` and `Author.sortName` to keyword `sort_name`. Include plain String `title`. On a fresh `Query.findAll()` add the ordered keys with `addSort(Sort.by(...))`, call `converter.updateQuery(query,Book.class)`, then iterate `query.getSort()` reading property and direction.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D05.1 · Intent | Sort by `[sortAuthor.sortName ASC, title DESC]`. | `[sortAuthor.sortName ASC, title DESC]` → `[sort_author.sort_name ASC, title DESC]`. | Each `@Field` supplies one stored segment. Title is the tie breaker. | One segment stays in Java spelling, the direction changes or title becomes primary. |
| D05.2 · Variation | Reverse only the order of the two keys. | `[title DESC, sortAuthor.sortName ASC]` → `[title DESC, sort_author.sort_name ASC]`. | Switching precedence does not change either key’s identity or direction. | A key moves, disappears or maps only when first. |
| D05.3 · Control | Sort by `title DESC` alone. | Both expose `[title DESC]`. | A field with no alias is already in stored spelling. | A changed property or direction. |
| D05.4 · Challenge | On the intent query set `ignoreCase()` and `nullsLast()` on the first `Sort.Order`. Inspect both orders after a second `updateQuery`. | Each revision keeps its intent sequence, with ignore-case true and `NULLS_LAST` on the first order only. | Field translation should not alter comparison options. Reprocessing a converted query should be idempotent. | Correct field names paired with missing flags, or an order duplicated on the second call. |
| D05.5 · Remaining defect | Request only `title.raw ASC` with `raw` defined in the index as a keyword subfield and no Java child beneath String `title`. | Predict `[title.raw ASC]` → `[title ASC]`. This would remove the selected subfield. | Issue #3081 reports a related regression. The landed recursion returns the scalar field when there is no nested entity. | The merged converter retains the complete `title.raw` key. |

**Evidence and limits.** Issue #3072 describes a nested path. The repository test checks a derived sort against request JSON. Checking the Java query before conversion would miss the change. [Issue #3081](https://github.com/spring-projects/spring-data-elasticsearch/issues/3081) describes the suffix problem before the later #3082 correction.

**Technical notes.** Use `org.springframework.data.domain.Sort.Order` in the `core.convert` fixture. `Query.findAll()` supplies a mutable StringQuery. The external subfield is a mapping assumption for the readback, with no server needed. The root POM declares `spring-data-elasticsearch` 5.5.0-SNAPSHOT, Spring Data Commons 3.5.0-SNAPSHOT and `elasticsearch-java` 8.17.2. This is a historical check. Compare the suffix outcome with the following case only after finishing both registered histories.

**Earlier work and fixture.** EW-2 and EW-3 check two mapped levels and a separate index-only suffix. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/35e7b45f1a988133c7b70a968ca673fc7ac233b0/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java) · [MappingElasticsearchConverter.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/42383624eadc79cdee0f564ad30c89d3eb486ae2/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java) · [RepositoryPartQueryIntegrationTests.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/42383624eadc79cdee0f564ad30c89d3eb486ae2/src/test/java/org/springframework/data/elasticsearch/core/query/RepositoryPartQueryIntegrationTests.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/42383624eadc79cdee0f564ad30c89d3eb486ae2/pom.xml) · [Related #3072](https://github.com/spring-projects/spring-data-elasticsearch/issues/3072)

## D06 · spring-projects/spring-data-elasticsearch#3082 — Preserve an index-only suffix on a mapped sort

The mapped sort path keeps extra segments such as `raw` beyond the last mapped Java property.

**Merged [#3082](https://github.com/spring-projects/spring-data-elasticsearch/pull/3082)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/2366f67bba249cdaa540ef98de8932997d0b4361...1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0) · [Routing](#comparison-index)

Parent `2366f67bba249cdaa540ef98de8932997d0b4361` → landed `1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0`

**Public scenario.** Initialize a `SimpleElasticsearchMappingContext` and a `MappingElasticsearchConverter` over it, calling `afterPropertiesSet()` on each. Map `Book.sortAuthor` to object field `sort_author` and `Author.sortName` to keyword `sort_name`. Include plain String `title`. On a fresh `Query.findAll()` add the ordered keys with `addSort(Sort.by(...))`, call `converter.updateQuery(query,Book.class)`, then iterate `query.getSort()` reading property and direction. Treat `raw` as an index-only subfield with no Java member.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D06.1 · Intent | Sort by `[sortAuthor.sortName.raw ASC, title DESC]`. | `[sort_author.sort_name ASC, title DESC]` → `[sort_author.sort_name.raw ASC, title DESC]`. | The first two segments have explicit aliases. The third names an index subfield outside the Java model. | An unconverted prefix, a missing suffix or altered precedence. |
| D06.2 · Variation | Reverse only the two orders. | `[title DESC, sort_author.sort_name ASC]` → `[title DESC, sort_author.sort_name.raw ASC]`. | The subfield belongs to the same order regardless of priority. | The suffix survives only in primary position or direction follows position. |
| D06.3 · Control | Omit `.raw` from the intent sort. | Both give `[sort_author.sort_name ASC, title DESC]`. | The #3074 behavior for completely mapped paths remains necessary. | A mapped segment disappears or the converter adds a suffix. |
| D06.4 · Challenge | Use two distinct subfields on the same leaf. Sort by `[sortAuthor.sortName.folded DESC, sortAuthor.sortName.raw ASC]`. | Parent gives `[sort_author.sort_name DESC, sort_author.sort_name ASC]`. Merge gives `[sort_author.sort_name.folded DESC, sort_author.sort_name.raw ASC]`. | Two index-only names must remain distinct under one shared prefix. | The merged path is correct for one key but both keys collapse or exchange suffixes. |

**Evidence and limits.** Issue #3081 describes an index-only suffix. The landed test checks `sortAuthor.sortName.raw` in generated JSON. These checks isolate the converter’s ordered query state, without drawing a conclusion about server-side sorting.

**Technical notes.** Use `core.convert.MappingElasticsearchConverter` and Spring Data Commons `Sort.Order`. Keep the query fresh because a converted instance can skip a subsequent update. The root POM declares `spring-data-elasticsearch` 5.5.0-SNAPSHOT, Spring Data Commons 3.5.0-SNAPSHOT and `elasticsearch-java` 8.17.2.

**Earlier work and fixture.** EW-2 and EW-3 add two different index-only suffixes beneath one mapped field. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/2366f67bba249cdaa540ef98de8932997d0b4361/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java) · [MappingElasticsearchConverter.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java) · [RepositoryPartQueryIntegrationTests.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/src/test/java/org/springframework/data/elasticsearch/core/query/RepositoryPartQueryIntegrationTests.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/pom.xml) · [Related #3081](https://github.com/spring-projects/spring-data-elasticsearch/issues/3081)

## D07 · spring-projects/spring-data-elasticsearch#3206 — Build an update referencing a stored script by name

A stored script name alone can supply the action for an update while remaining distinguishable from inline source.

**Merged [#3206](https://github.com/spring-projects/spring-data-elasticsearch/pull/3206)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f...69746441e1341434d0a795b568ff205c25f652f1) · [Routing](#comparison-index)

Parent `e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f` → landed `69746441e1341434d0a795b568ff205c25f652f1`

**Public scenario.** Start from `UpdateQuery.builder("doc-7")`. Set only `withScriptName("inc")`, call `build()` and capture rejection or the getters `getId()`, `getScriptName()`, `getScript()` and `getDocument()` in that order. Use a new builder for each independent input.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D07.1 · Intent | Stored name `inc` only. | `IllegalArgumentException` → `[doc-7,inc,null,null]`. | A stored action needs a stable identifier, with no inline source or document. | The merge rejects the action or stores the name in the source slot. |
| D07.2 · Variation | Change only the stored name to `decrement`. | `IllegalArgumentException` → `[doc-7,decrement,null,null]`. | Stored references distinguish names exactly. | The merged result keeps the first name or loses the document identifier. |
| D07.3 · Control | Omit the name as well, leaving only the id. | Both throw `IllegalArgumentException` at build time. Message wording may differ. | An identifier alone specifies no update action. | Either revision constructs an actionless update. |
| D07.4 · Challenge | Keep `inc` and add `withParams(Map.of("step",2))`. Read `getScriptData().scriptName()` and `getParams()` as well. | `IllegalArgumentException` → the intent tuple, nested name `inc`, and exactly one `step` value of integer 2. | A named, parameterized action must carry both the reference and its arguments. | Construction succeeds but the nested name or argument is lost. |

**Evidence and limits.** Issue #3205 describes a parameterized stored script. The added tests mainly check successful construction. The getters distinguish a usable model from an empty object. Transport encoding and script execution remain separate questions.

**Technical notes.** Use `core.query.UpdateQuery` and its ScriptData view. No script store or client connection is required. The root POM declares `spring-data-elasticsearch` 6.1.0-SNAPSHOT, Spring Data Commons 4.1.0-SNAPSHOT and `elasticsearch-java` 9.2.1.

**Earlier work and fixture.** EW-4 is declined for this builder. Its required action is independent of field equality. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f/src/main/java/org/springframework/data/elasticsearch/core/query/UpdateQuery.java) · [UpdateQuery.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/69746441e1341434d0a795b568ff205c25f652f1/src/main/java/org/springframework/data/elasticsearch/core/query/UpdateQuery.java) · [UpdateQueryTest.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/69746441e1341434d0a795b568ff205c25f652f1/src/test/java/org/springframework/data/elasticsearch/core/query/UpdateQueryTest.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/69746441e1341434d0a795b568ff205c25f652f1/pom.xml) · [Related #3205](https://github.com/spring-projects/spring-data-elasticsearch/issues/3205)

## D08 · spring-projects/spring-data-elasticsearch#3337 — Preserve adjacent nanosecond timestamps

The nanosecond format can distinguish instants less than one microsecond apart.

**Merged [#3337](https://github.com/spring-projects/spring-data-elasticsearch/pull/3337)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/cc7bd2b729efbe05092fff16e91ef94feccdd189...cd1bd5246635e01033a37b3bd6d5ffadd25deba9) · [Routing](#comparison-index)

Parent `cc7bd2b729efbe05092fff16e91ef94feccdd189` → landed `cd1bd5246635e01033a37b3bd6d5ffadd25deba9`

**Public scenario.** Use `ElasticsearchDateConverter.of(DateFormat.strict_date_optional_time_nanos)` and `Instant.parse("2026-08-28T02:58:45.643933764Z")`. Call `format`, inspect the complete UTC string, then call `parse(text, Instant.class)` and compare epoch second and nanoseconds. All suffixes below follow the fixed prefix `2026-08-28T02:58:45`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D08.1 · Intent | Format and parse the fixed instant. | `.643933Z` with 643933000 ns → `.643933764Z` with 643933764 ns. Epoch second unchanged. | The fractional part represents exactly 643933764 billionths of one second. | The merged suffix rounds, truncates or parses to a different second. |
| D08.2 · Variation | Add exactly one nanosecond to the input. | `.643933Z` with 643933000 ns → `.643933765Z` with 643933765 ns. | Both inputs occupy the same microsecond but differ at the last decimal place. | The merged instants collapse or differ by more than 1 ns. |
| D08.3 · Control | Switch only to `DateFormat.strict_date_optional_time` at the original instant. | Both emit `.643Z` and parse to 643000000 ns. | The sibling format specifies millisecond precision. | The sibling gains or loses precision. |
| D08.4 · Challenge | Use JDK `Instant.parse` on each of the two formatted strings. Measure `Duration.between(first,second).toNanos()`. | 0 → 1, with the original epoch second preserved. | An independent ISO reader should be able to recover the exact interval. | The library reads its own output but the independent reader rejects it or sees the wrong delta. |
| D08.5 · Remaining defect | Pass the literal parent output ending `.643933Z` into the nanos converter’s `parse(text,Instant.class)` on each revision. | Predict success at 643933000 ns → `DateTimeParseException` for the same saved value. | The formatter now requires nine fractional digits, giving old six-digit records a possible compatibility break. | The new reader accepts the six-digit text at the original instant. |

**Evidence and limits.** Issue #3334 supplies the fixed instant. The test uses a local date-time round trip. A self-round-trip cannot show whether existing serialized values remain readable. The last prediction is scoped to this converter, with no claim about fallbacks in an entity reader.

**Technical notes.** Use the `core.convert.ElasticsearchDateConverter` Instant overloads. `java.util.Date` loses precision before this property can be observed. Keep the fixture in UTC. The root POM declares `spring-data-elasticsearch` 6.2.0-SNAPSHOT, Spring Data Commons 4.2.0-SNAPSHOT and `elasticsearch-java` 9.5.2. The [formatter factory](https://github.com/spring-projects/spring-data-elasticsearch/blob/cd1bd5246635e01033a37b3bd6d5ffadd25deba9/src/main/java/org/springframework/data/elasticsearch/core/convert/ElasticsearchDateConverter.java) consumes the enum pattern in both directions.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/cc7bd2b729efbe05092fff16e91ef94feccdd189/src/main/java/org/springframework/data/elasticsearch/annotations/DateFormat.java) · [DateFormat.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/cd1bd5246635e01033a37b3bd6d5ffadd25deba9/src/main/java/org/springframework/data/elasticsearch/annotations/DateFormat.java) · [ElasticsearchDateConverterUnitTests.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/cd1bd5246635e01033a37b3bd6d5ffadd25deba9/src/test/java/org/springframework/data/elasticsearch/core/convert/ElasticsearchDateConverterUnitTests.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/cd1bd5246635e01033a37b3bd6d5ffadd25deba9/pom.xml) · [Related #3334](https://github.com/spring-projects/spring-data-elasticsearch/issues/3334)

## D09 · spring-projects/spring-data-elasticsearch#2975 — Exclude a multi-field’s stored name while retaining its index mapping

The generated source-exclusion list honors the main annotation on a multi-field without suppressing its indexed subfield.

**Merged [#2975](https://github.com/spring-projects/spring-data-elasticsearch/pull/2975)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/81eb1679815648a5f69016c4c831bb090b976bfb...555b5702467a904ecd40bac486d3ba4bdb71a744) · [Routing](#comparison-index)

Parent `81eb1679815648a5f69016c4c831bb090b976bfb` → landed `555b5702467a904ecd40bac486d3ba4bdb71a744`

**Public scenario.** Create an `@Document(indexName="books")` class with a single String `label`. Give it `@MultiField` with a main `@Field(name="display",type=FieldType.Text,excludeFromSource=true)` and `@InnerField(suffix="keyword",type=FieldType.Keyword)`. Supply an initialized `MappingElasticsearchConverter` over `SimpleElasticsearchMappingContext` to `new MappingBuilder(converter)`. Call `buildPropertyMapping(clazz)` and read the returned JSON tree.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D09.1 · Intent | Build the single-field mapping and read `_source.excludes`. | Absent → exactly `[display]`. | Only the main field is a source member and its stored name is `display`. | The merged list is missing or contains the Java name or an inner-field path. |
| D09.2 · Variation | Change only `excludeFromSource` to false on an otherwise identical class. | Both omit `_source.excludes`. | Without an exclusion request there are no paths to suppress. | An exclusion is emitted on either revision. |
| D09.3 · Control | Use a plain `@Field` with the same name, type and true flag in place of the multi-field. | Both yield exactly `[display]`. | A direct field already supports exclusion. | The direct field stops contributing its alias or contributes it twice. |
| D09.4 · Challenge | For the intent class inspect `properties.display.type` and `properties.display.fields.keyword.type` in the same returned tree. | Both yield `[text,keyword]`, while the exclusion changes as in the intent. | A source exclusion affects stored source independently of the indexed field definitions. | The new exclusion is present but either searchable field definition disappears. |

**Evidence and limits.** Issue #2971 identifies the nested annotation. The landed test combines several exclusions. This isolated fixture distinguishes the main alias from an unrelated exclusion. A substring match for `display` would also match the properties tree.

**Technical notes.** Use `core.index.MappingBuilder` and a JSON tree reader. Other metadata such as `_class` lies outside the claim. The root POM declares `spring-data-elasticsearch` 5.4.0-SNAPSHOT, Spring Data Commons 3.4.0-SNAPSHOT and `elasticsearch-java` 8.15.0.

**Earlier work and fixture.** No earlier fixture for this repository surfaced in the reviewed checkout. Start from the pinned sources below.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/81eb1679815648a5f69016c4c831bb090b976bfb/src/main/java/org/springframework/data/elasticsearch/core/index/MappingBuilder.java) · [MappingBuilder.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/555b5702467a904ecd40bac486d3ba4bdb71a744/src/main/java/org/springframework/data/elasticsearch/core/index/MappingBuilder.java) · [MappingBuilderUnitTests.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/555b5702467a904ecd40bac486d3ba4bdb71a744/src/test/java/org/springframework/data/elasticsearch/core/index/MappingBuilderUnitTests.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/555b5702467a904ecd40bac486d3ba4bdb71a744/pom.xml) · [Related #2971](https://github.com/spring-projects/spring-data-elasticsearch/issues/2971)

## D10 · spring-projects/spring-data-elasticsearch#3023 — Read a scripted field through its declared alias

A script result stored under an explicit field alias populates the matching Java property even when the Java name is absent.

**Merged [#3023](https://github.com/spring-projects/spring-data-elasticsearch/pull/3023)** · [Full comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5...944e7e81ddf0482ea996be32253c9cbfd65d1e4f) · [Routing](#comparison-index)

Parent `5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5` → landed `944e7e81ddf0482ea996be32253c9cbfd65d1e4f`

**Public scenario.** Use an initialized `MappingElasticsearchConverter` with `SimpleElasticsearchMappingContext`. Create a bean whose `@ScriptedField(name="rating-score") String score` and `@ScriptedField String plain` both default to `""`. Use the test’s public `SearchDocumentAdapter` constructor over `Document.create()` with zero score, empty sort values, empty highlight and inner-hit maps and null optional metadata. Put singleton lists `rating-score=[gold]` and `plain=[ok]` in the fields map. Call `read(Bean.class,document)` and inspect `[getScore(),getPlain()]`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| D10.1 · Intent | Read the alias and plain fields from the empty-source document. | `["",ok]` → `[gold,ok]`. | The annotation chooses the field key. The unaliased property uses its own name. | The alias value is lost or assigned to the plain property. |
| D10.2 · Variation | Change only the `rating-score` value from `gold` to `silver`. | `["",ok]` → `[silver,ok]`. | The observed value should follow the field payload independently of the key. | The merge retains gold, leaves the default or changes the other property. |
| D10.3 · Control | Remove only the `rating-score` entry. | Both yield `["",ok]`. | The missing field should leave the initialized property untouched. | The default becomes null or the plain property no longer maps. |
| D10.4 · Challenge | Keep the intent document and add `score=[bronze]` under the Java spelling. | Both yield `[gold,ok]`. The new, unrelated key must leave the merged intent result unchanged. | Explicit alias precedence selects `rating-score`. On the parent the additional key is predicted to enable the previously skipped assignment. | The Java-name decoy supplants the alias or adding it changes the merged result. |

**Evidence and limits.** Issue #3022 and `shouldPopulateScriptedFields` support reading a custom name. The colliding-key observation is a separate prediction. Merely checking for a non-null result bean would accept an unchanged property.

**Technical notes.** Use `core.document.SearchDocumentAdapter`, `core.convert.MappingElasticsearchConverter` and a fresh fields map on each invocation. No script engine or search request is involved. The root POM declares `spring-data-elasticsearch` 5.5.0-SNAPSHOT, Spring Data Commons 3.5.0-SNAPSHOT and `elasticsearch-java` 8.16.1.

**Earlier work and fixture.** EW-2 adds scripted values that collide with a Java property spelling. No prior deployment for this repository was identified.

**Sources.** [Parent source](https://github.com/spring-projects/spring-data-elasticsearch/blob/5f297f1dc3da9102e6d0a58b8e1a1f4c73c3d4b5/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java) · [MappingElasticsearchConverter.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/944e7e81ddf0482ea996be32253c9cbfd65d1e4f/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java) · [MappingElasticsearchConverterUnitTests.java](https://github.com/spring-projects/spring-data-elasticsearch/blob/944e7e81ddf0482ea996be32253c9cbfd65d1e4f/src/test/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverterUnitTests.java) · [pom.xml](https://github.com/spring-projects/spring-data-elasticsearch/blob/944e7e81ddf0482ea996be32253c9cbfd65d1e4f/pom.xml) · [Related #3022](https://github.com/spring-projects/spring-data-elasticsearch/issues/3022)

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| D01 | `subject-15b69ce20579` | 1 | `afa53d1f4944404fc22bfae90f49a960017dadd1aa94cac219c1301108371b3d` |
| D02 | `subject-15b69ce20579` | 1 | `cce84ab54e3fa572a33481b4b441964e9cbab4a549578e2d0e76c74ef0579be7` |
| D03 | `subject-15b69ce20579` | 2 | `df725b434a540e277802295e01bf27c80bd25a6fb307f8ca3574fcb09c870799` |
| D04 | `subject-15b69ce20579` | 3 | `ee16ced60f2c88409cf7f6d82f8b7251c4f38c03070aefbcdab7e3433643107e` |
| D05 | `subject-15b69ce20579` | 2 | `676a8f30aebbcea104519892c5cf9fa7125f95bdd84805de291d7e02de3e6252` |
| D06 | `subject-15b69ce20579` | 2 | `cd39facc004fea8f774fd0ef1220655b70eea772c041cc7048d9af04be95af25` |
| D07 | `subject-15b69ce20579` | 2 | `9cd010d6ff162d430fcdde545982115c82260010829508d4c0e7949625d5cb6f` |
| D08 | `subject-15b69ce20579` | 3 | `9b737b6987186ee562f7e30db4d6a33f72bc0da99eb83af563b892933e8ea16c` |
| D09 | `subject-15b69ce20579` | 2 | `5fe610be167cea56729053b3ba68b381cafd7d64bba00f46e7a58426004542b9` |
| D10 | `subject-15b69ce20579` | 2 | `54052e010228b4e01d792bdce23b7188530cb32f085b3a770dff146b685143b3` |

## Stopping point

Account for all ten comparisons and all 43 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
