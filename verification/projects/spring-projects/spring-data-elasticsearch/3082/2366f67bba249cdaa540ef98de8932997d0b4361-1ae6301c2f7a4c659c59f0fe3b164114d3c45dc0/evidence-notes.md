# Where nested sort name translation stops

[Caller](public/caller/PublicCaller.java) · [Registered histories](plan.json) · [JVM readbacks](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/observations.json) · [Executed classpath](runs/20261215-023957-spring-05-data-obser-d06-b1975f6c/runtime.json) · [Review](review.md)

The landing keeps `folded` and `raw` distinct on the same mapped leaf. It also keeps `title.raw` intact in D06.5, which repeats [D05.5](../../3074/35e7b45f1a988133c7b70a968ca673fc7ac233b0-42383624eadc79cdee0f564ad30c89d3eb486ae2/public/comparison.json) unchanged. The two comparisons have different Git parents. The repeated input connects the observations without transferring a verdict between them.

## A suffix that shares a name with a Java property

Suppose the index has a `variant` object under `sort_author` with a literal leaf named `sortName`. The Java Author has no `variant`, and its own `sortName` maps to `sort_name`. On the same Book model, run the `once sortAuthor.variant.sortName ASC` history.

| D06.6 | First sort key |
|---|---|
| Caller selection under this index assumption | `sort_author.variant.sortName` |
| Parent | `sort_author.variant` |
| Landing | `sort_author.variant.sort_name` |

The [parent](https://github.com/spring-projects/spring-data-elasticsearch/blob/2366f67bba249cdaa540ef98de8932997d0b4361/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java#L1450-L1477) drops the tail after the unknown property. The [landing](https://github.com/spring-projects/spring-data-elasticsearch/blob/1ae6301c2f7a4c659c59f0fe3b164114d3c45dc0/src/main/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.java#L1434-L1481) copies the components, but after failing to find `variant` it continues looking up names on Author. The next name happens to match an Author field. The observed alias therefore belongs to a sibling of the assumed index-only object.

**Question for the maintainers.** Once the path leaves the Java model, should the entire remaining suffix be literal? Under that rule the landing still selects a different key. If the API supports only suffixes after a known scalar leaf, this input may be outside the contract. No query reached a cluster.
