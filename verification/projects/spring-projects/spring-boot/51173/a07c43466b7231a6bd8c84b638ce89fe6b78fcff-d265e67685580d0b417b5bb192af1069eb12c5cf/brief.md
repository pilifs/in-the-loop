# Spring Boot smoke-test provider

https://github.com/spring-projects/spring-boot/pull/51173

a07c43466b7231a6bd8c84b638ce89fe6b78fcff to d265e67685580d0b417b5bb192af1069eb12c5cf. The pinned S19 smoke test starts OAuth discovery at api.login.yahoo.com. Its recorded closed-network setup withheld the task on both revisions. A local provider fixture is needed to measure the same public operation offline.

The pin request is `verification/setups/assembly-spring-boot-51173/request.json`.
