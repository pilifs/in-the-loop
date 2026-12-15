# A reader can close its old manager again after a failed reopen

J07.5 uses a recording manager which accepts and records each close. The [caller](public/caller/PublicCaller.java) selects `reuse`. Both original revisions produced the following order.

1. Open on a fresh context. The factory returns m1.
2. Close the reader. The reader calls `m1.close()` and returns.
3. Open the same reader with another fresh context. The factory throws e from its second call to `createEntityManager(Map)`. The reader throws `ItemStreamException` with that same e as the cause.
4. Close after that failure. The reader calls `m1.close()` a second time and returns.

[Both JVMs](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json) · [Registered claim](plan.json) · [Review](review.md)

## Why the null check does not cover this path

[Acquisition](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/JpaPagingItemReader.java#L185-L198) assigns the field only after the factory returns. Neither the [parent](https://github.com/spring-projects/spring-batch/blob/c15bfcea73563f46fa030e1e978c50666b422019/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/JpaPagingItemReader.java#L259-L266) nor the [landing](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/JpaPagingItemReader.java#L259-L267) clears it on close. A failed subsequent acquisition leaves the old reference visible.

J07.3 established that the ordinary successful path closes once. J07.4 distinguishes a clean first failure from reuse. The first acquisition throws, so the field is still null. Only the landing reaches the [paging reset](https://github.com/spring-projects/spring-batch/blob/2c02bb783ae8461c697ce47c1966a8da01ef2278/spring-batch-infrastructure/src/main/java/org/springframework/batch/infrastructure/item/database/AbstractPagingItemReader.java#L145-L161) during cleanup, allowing the second acquisition to succeed.

**Maintainer question** · Must cleanup following a failed reopen leave managers from earlier lifecycles alone, or may it invoke close again? The observations settle the call count. This proxy exercised no query, transaction or provider-specific error on repeated close.
