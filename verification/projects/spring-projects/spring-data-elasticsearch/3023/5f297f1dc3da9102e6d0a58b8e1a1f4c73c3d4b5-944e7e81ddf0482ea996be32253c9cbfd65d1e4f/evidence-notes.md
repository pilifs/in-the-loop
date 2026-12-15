# What happens when only the Java spelling is present?

All four original histories matched. The extra D10.5 history exposed a wrong prediction about the property initializer. The source was empty in all five histories. The separate unaliased property always read `ok`.

| Fields in addition to plain | Parent score | Landing score |
|---|---|---|
| Only rating-score set to gold | Empty string | gold |
| Only rating-score set to silver | Empty string | silver |
| Neither spelling | Empty string | Empty string |
| rating-score set to gold and score set to bronze | gold | gold |
| Only score set to bronze | null | **bronze** |

The [original prediction](plan.json) for the last row was null on the parent and the empty initializer on the landing. The [observation](runs/20261215-023957-spring-05-data-obser-d10-2714da52/observations.json) refutes the landing prediction. The [caller](public/caller/PublicCaller.java) distinguishes a null reference from an empty string.

## Two opportunities to assign a value

[SearchDocumentAdapter.get](https://github.com/spring-projects/spring-data-elasticsearch/blob/944e7e81ddf0482ea996be32253c9cbfd65d1e4f/src/main/java/org/springframework/data/elasticsearch/core/document/SearchDocumentAdapter.java#L189-L207) falls back to the fields map when the source lacks a key. The converter [reads regular properties first](https://github.com/spring-projects/spring-data-elasticsearch/blob/944e7e81ddf0482ea996be32253c9cbfd65d1e4f/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java#L360-L396). Its [scripted pass](https://github.com/spring-projects/spring-data-elasticsearch/blob/944e7e81ddf0482ea996be32253c9cbfd65d1e4f/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java#L653-L667) checks the resolved alias. If that alias is absent, the pass leaves whatever value was already read. The parent instead enters the scripted pass on the presence of the Java spelling and resolves a missing alias to null.

A [separate assessment](assessments/alias-fallback/plan.json) was registered after this disagreement. It compares direct document reads and independent ordinary and annotated beans, then introduces a source value. The earlier failed prediction stays here. These checks do not measure internal writes or run an Elasticsearch script.

[Original review](review.md)
