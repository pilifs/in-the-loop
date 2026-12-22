# Spring Boot's JUL logger list throws once after a logger is garbage collected

On the landing of Spring Boot #52826, JavaLoggingSystem.getLoggerConfigurations throws NullPointerException when the JDK still lists the name of a logger it has reclaimed, then returns on the next call. The parent returns the list both times. One registered witness on the two pinned 4.0.11-SNAPSHOT archives with Temurin 25.0.5. By source reading the 4.0.11, 4.1.4 and 4.2.1 tags carry the same code. No released archive or Actuator endpoint was run, and no upstream report was found on 22 December 2026.

- [evidence-notes.md](../../../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md)
- [plan.json](../../../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/plan.json)
- [PublicCaller.java](../../../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/public/caller/PublicCaller.java)

```json
{
  "brief": "boot-u16-u20-logging",
  "evidence": {
    "verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md": "ebc290edd7bac2a0dc49401e95d0057e529ce8cbe6877f3dcade27da9ae25a5c",
    "verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/plan.json": "282beb11c1f898f31f81922e7c25294286dad78145e652eba64feedf0c8e163a",
    "verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/public/caller/PublicCaller.java": "d6656e04cf1e6faaf3b18dd42a97bfed3b60b229a0dec805981a0ccb58881131"
  },
  "id": "jul-logger-list-reclaimed-logger",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "On the landing of Spring Boot #52826, JavaLoggingSystem.getLoggerConfigurations throws NullPointerException when the JDK still lists the name of a logger it has reclaimed, then returns on the next call. The parent returns the list both times. One registered witness on the two pinned 4.0.11-SNAPSHOT archives with Temurin 25.0.5. By source reading the 4.0.11, 4.1.4 and 4.2.1 tags carry the same code. No released archive or Actuator endpoint was run, and no upstream report was found on 22 December 2026.",
  "title": "Spring Boot's JUL logger list throws once after a logger is garbage collected"
}
```
