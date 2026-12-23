# Spring Boot #52871 drops the resolver of a primary resource customizer

With the resource chain enabled, a primary MVC customizer that adds its own resolver keeps it on the parent and loses it on the merge without a message. Boot's own customizer runs last and replaces the chain. Observed on both pinned builds. Whether this is intended is open.

- [boot-v09-v10-liquibase-mvc-results.md](../../../../llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md)
- [plan.json](../../../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/plan.json)
- [PublicCaller.java](../../../../verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/public/caller/PublicCaller.java)

```json
{
  "brief": "boot-v09-v10-liquibase-mvc",
  "evidence": {
    "llm-dlc/loops/boot-v09-v10-liquibase-mvc-results.md": "e48c734d71e6a30c8b15f2202a3c95d474c75b1e6ee1ef73cf7dbb05b8cb11a9",
    "verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/plan.json": "0f6696d743599ed190727d143f4a483c9226473c603ec41aae4652ce263dc1f8",
    "verification/projects/spring-projects/spring-boot/52871/8fd61afa69e2559a86390f01aff2c17c45f21f52-a0d427d4b53e22dacc61b99efcdedc5243b19366/public/caller/PublicCaller.java": "4eeabbb1f30da59f5d0cc62fc67bee2267edbad37fde3cebd9fc9ff37ad53ec3"
  },
  "id": "boot-mvc-primary-resource-chain",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "With the resource chain enabled, a primary MVC customizer that adds its own resolver keeps it on the parent and loses it on the merge without a message. Boot's own customizer runs last and replaces the chain. Observed on both pinned builds. Whether this is intended is open.",
  "title": "Spring Boot #52871 drops the resolver of a primary resource customizer"
}
```
