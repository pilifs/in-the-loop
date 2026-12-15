# The document lookup already returns the Java-name field

The [original D10.5 observation](../../review.md) disagreed with the prediction for the landing. This follow-up was registered after that result. It adds two independent checks. One reads the public adapter directly. The other converts a fresh copy to an ordinary bean without a scripted annotation. A third copy goes to the annotated bean. The unaliased script property always reads `ok`.

| History | Source score | Fields map | containsKey / get for score | Ordinary score on both | Scripted parent | Scripted landing |
|---|---|---|---|---|---|---|
| D10.F1 | absent | score=bronze | false / [bronze] | bronze | null | bronze |
| D10.F2 | absent | score=copper | false / [copper] | copper | null | copper |
| D10.F3 | absent | neither spelling | false / null | empty | empty | empty |
| D10.F4 | silver | score=bronze | true / silver | silver | null | silver |
| D10.F5 | absent | score=bronze, rating-score=gold | false / [bronze] | bronze | gold | gold |

The direct read and the unannotated bean agree on where the initial value comes from. A source value takes priority over the same field in the fields map. A present script alias wins afterward. Without the alias, the landing retains the ordinary value while the parent can clear it to null. The caller observes final values only. Whether a missing script alias should permit this fallback is a contract question.

[Plan](plan.json) · [Caller](public/caller/PublicCaller.java) · [Both revisions](runs/20261215-032603-spring-05-data-contr-d10-8c6bf329/observations.json) · [Source explanation](../../evidence-notes.md)
