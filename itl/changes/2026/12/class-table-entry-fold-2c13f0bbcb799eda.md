# Recognize fresh JDK maps in class lookup initializers

On Temurin 21.0.13+9 a fresh capacity map has three constructor fields. The native checker can again prove the class lookups and refute the wrong lookup. It still refuses conflicting writes, earlier entries, cached views, null source values and the wrong map type. See VF-NEW-class-table-entry-fold.

- [class_tables.rs](../../../../lib/src/bmc/class_tables.rs)
- [claims.rs](../../../../lib/tests/claims.rs)
- [ClassTableChecks.java](../../../../lib/tests/fixtures/claims/claims/ClassTableChecks.java)

```json
{
  "evidence": {
    "lib/src/bmc/class_tables.rs": "cdbf11cab2e07585e516f63eff0152116fadbee1f29455c843515e30ccc45e09",
    "lib/tests/claims.rs": "18d16fa95c49d28f5c64f8faad8b7e446b835eae5f0e929048c0c368ca077d24",
    "lib/tests/fixtures/claims/claims/ClassTableChecks.java": "2feb3e77b3dacf021db84f5af85fd8a385994d8161734e027301395e94fa73f7"
  },
  "id": "class-table-entry-fold",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "On Temurin 21.0.13+9 a fresh capacity map has three constructor fields. The native checker can again prove the class lookups and refute the wrong lookup. It still refuses conflicting writes, earlier entries, cached views, null source values and the wrong map type. See VF-NEW-class-table-entry-fold.",
  "title": "Recognize fresh JDK maps in class lookup initializers"
}
```
