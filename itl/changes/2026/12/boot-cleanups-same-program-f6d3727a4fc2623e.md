# Two Spring Boot cleanups compile to the same program

Spring Boot #52994 leaves five kept modules byte for byte equal, and #52925 changes only line numbers in one class file. The ten other main classes of #52994 were compared as source. Its new Checkstyle rule does not match generic arrays, by its expression and not by a run of Checkstyle.

- [boot-v05-v06-servlet-tomcat-results.md](../../../../llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md)
- [source-checks.json](../../../../verification/experiments/boot-v05-v06-servlet-tomcat/source-checks.json)
- [source_checks.py](../../../../verification/experiments/boot-v05-v06-servlet-tomcat/source_checks.py)

```json
{
  "brief": "boot-v05-v06-servlet-tomcat",
  "evidence": {
    "llm-dlc/loops/boot-v05-v06-servlet-tomcat-results.md": "ca9921b5130813dd8996ad28a373f4c7583d4f90cd1c7874f8e3c38a8e2d967c",
    "verification/experiments/boot-v05-v06-servlet-tomcat/source-checks.json": "8aa2ff6e943c3907c607b15ddcfa2d665e94d662be9c06cb2f894a1159295155",
    "verification/experiments/boot-v05-v06-servlet-tomcat/source_checks.py": "0aa4a8c71f579738cc1634ac9f3a5659312f12ed4e4c1b200f7864371a319230"
  },
  "id": "boot-cleanups-same-program",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Spring Boot #52994 leaves five kept modules byte for byte equal, and #52925 changes only line numbers in one class file. The ten other main classes of #52994 were compared as source. Its new Checkstyle rule does not match generic arrays, by its expression and not by a run of Checkstyle.",
  "title": "Two Spring Boot cleanups compile to the same program"
}
```
