# Spring Boot's buildpack JSON projections never answer toString, hashCode or equals

On both pinned revisions of Spring Boot #53002, toString(), hashCode() and equals on a projection that MappedObject creates never return a value. The handler invokes a method of Object on the proxy again until the stack is exhausted. Each call ended in NoClassDefFoundError with root cause StackOverflowError, and getName() returned afterwards. One witness on the pinned 4.0.11-SNAPSHOT buildpack archives with Temurin 25.0.5. By source reading the statement dates from 2019 and the default branch had it on 22 December 2026. Boot's own projections were not run. No upstream report was found.

- [boot-u41-u45-resources-results.md](../../../../llm-dlc/loops/boot-u41-u45-resources-results.md)
- [evidence-notes.md](../../../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/evidence-notes.md)
- [plan.json](../../../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/plan.json)
- [PublicCaller.java](../../../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/public/caller/PublicCaller.java)

```json
{
  "brief": "boot-u41-u45-resources",
  "evidence": {
    "llm-dlc/loops/boot-u41-u45-resources-results.md": "9515806bed64fed10fcb7d72dfc03b3661cb9a3ee5308f94f467078ee9fe36a8",
    "verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/evidence-notes.md": "73e837cf109cea523db66c0e6409dc137941ca4d9bf70093707e0879625cb829",
    "verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/plan.json": "ff2eda61877c28f8dd686efedf2073b7b0dfeedd21b568714790014766ac7875",
    "verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/public/caller/PublicCaller.java": "f453d692352c00b80c8376ee2538a358bf28229bdbc554d6954a198312bd58f6"
  },
  "id": "buildpack-projection-object-methods",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "On both pinned revisions of Spring Boot #53002, toString(), hashCode() and equals on a projection that MappedObject creates never return a value. The handler invokes a method of Object on the proxy again until the stack is exhausted. Each call ended in NoClassDefFoundError with root cause StackOverflowError, and getName() returned afterwards. One witness on the pinned 4.0.11-SNAPSHOT buildpack archives with Temurin 25.0.5. By source reading the statement dates from 2019 and the default branch had it on 22 December 2026. Boot's own projections were not run. No upstream report was found.",
  "title": "Spring Boot's buildpack JSON projections never answer toString, hashCode or equals"
}
```
