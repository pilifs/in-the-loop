# A mapped gRPC channel name is supported and cannot be created

In Spring Boot 4.1 a name that only an application's customizer maps to an in-process target passes supports, and createChannel throws. It was so before and after #52984. One channel property avoids it.

- [boot-v01-v02-grpc-results.md](../../../../llm-dlc/loops/boot-v01-v02-grpc-results.md)

```json
{
  "brief": "boot-v01-v02-grpc",
  "evidence": {
    "llm-dlc/loops/boot-v01-v02-grpc-results.md": "0b47b33a793a699b845350d5a50cf002cd8936abc785f5b8797d918ca2b0ddfb"
  },
  "id": "boot-grpc-mapped-in-process-name",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "In Spring Boot 4.1 a name that only an application's customizer maps to an in-process target passes supports, and createChannel throws. It was so before and after #52984. One channel property avoids it.",
  "title": "A mapped gRPC channel name is supported and cannot be created"
}
```
