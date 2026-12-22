# Start a public comparison's histories under a named default charset

A deployment in a caller's runtime file can name fileEncoding, and its histories then start with that default charset in place of UTF-8. Spring Boot #53040 needed it: its two revisions agree under UTF-8 and differ under ISO-8859-1. The caller returns Charset.defaultCharset() with each answer, since a JDK may ignore the name. Schedule exploration refuses such a deployment.

- [public_comparison.py](../../../../examples/tools/targets/public_comparison.py)
- [test_upgrade_review.py](../../../../examples/tools/targets/test_upgrade_review.py)
- [boot-u41-u45-resources-results.md](../../../../llm-dlc/loops/boot-u41-u45-resources-results.md)
- [project-proof.md](../../../../llm-dlc/project-proof.md)
- [runtime.json](../../../../verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/public/runtime.json)

```json
{
  "brief": "boot-u41-u45-resources",
  "evidence": {
    "examples/tools/targets/public_comparison.py": "142a088ea012ee513b4c4fc5a9cb098bad9ca5f154718a52055a46fb4731e51a",
    "examples/tools/targets/test_upgrade_review.py": "8996cfc790028b17055259d4360ad5121f740832fb72777f5c5e24d0c2684ff0",
    "llm-dlc/loops/boot-u41-u45-resources-results.md": "9515806bed64fed10fcb7d72dfc03b3661cb9a3ee5308f94f467078ee9fe36a8",
    "llm-dlc/project-proof.md": "bacb3375e9f0efb3447fda0c7b5c8555f36f2d62972150bf5d47a4c1daf533ae",
    "verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/public/runtime.json": "27b284da0e1b56d6b55efcc8e924e5284b2ad6b71a202b8e4235729a1d5bf1bd"
  },
  "id": "deployment-default-charset",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A deployment in a caller's runtime file can name fileEncoding, and its histories then start with that default charset in place of UTF-8. Spring Boot #53040 needed it: its two revisions agree under UTF-8 and differ under ISO-8859-1. The caller returns Charset.defaultCharset() with each answer, since a JDK may ignore the name. Schedule exploration refuses such a deployment.",
  "title": "Start a public comparison's histories under a named default charset"
}
```
