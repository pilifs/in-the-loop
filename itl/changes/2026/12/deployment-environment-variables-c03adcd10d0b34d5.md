# Give a public comparison's histories environment variables by deployment

A deployment in a caller's runtime file can name environment variables, and each of its history JVMs starts with them beside the launcher's own five. The launch refuses its own names and the ones a JVM or its loader reads. Spring Boot #52878 needed it: the constructor under observation reads the process environment. Three deployments on one class path each reported their own OTEL_ variables and no other. Schedule exploration refuses such a deployment.

- [public_comparison.py](../../../../examples/tools/targets/public_comparison.py)
- [test_upgrade_review.py](../../../../examples/tools/targets/test_upgrade_review.py)
- [boot-u46-u50-customization-results.md](../../../../llm-dlc/loops/boot-u46-u50-customization-results.md)
- [project-proof.md](../../../../llm-dlc/project-proof.md)
- [runtime.json](../../../../verification/projects/spring-projects/spring-boot/52878/cfdaceca6eba4bc587ef71950ef6f9e48068babc-7af5fd93030caeb1216c75819b49ee162bf73953/public/runtime.json)

```json
{
  "brief": "boot-u46-u50-customization",
  "evidence": {
    "examples/tools/targets/public_comparison.py": "f4db6d648d235537f7fe9a8d45c3f165e6844cc7926ad010936fd38cc5e21b98",
    "examples/tools/targets/test_upgrade_review.py": "c5ed94cbcd9299ad18052a6d2801b684f957f85d8d3e8fdde9aabef75c400104",
    "llm-dlc/loops/boot-u46-u50-customization-results.md": "9cd19577b2637d3bbc8f0b267fd85588e6cd038a9a4b56da1de3e42645eab0ac",
    "llm-dlc/project-proof.md": "7904a1ec33401bca39c2f3dce6a4d36e9f0643e8ce63d3f1362da234ca7968ad",
    "verification/projects/spring-projects/spring-boot/52878/cfdaceca6eba4bc587ef71950ef6f9e48068babc-7af5fd93030caeb1216c75819b49ee162bf73953/public/runtime.json": "a1f8b7c10b2d09e1bdc26ed27609e55c9b368b3010831bb382f5c6b08d9afe37"
  },
  "id": "deployment-environment-variables",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A deployment in a caller's runtime file can name environment variables, and each of its history JVMs starts with them beside the launcher's own five. The launch refuses its own names and the ones a JVM or its loader reads. Spring Boot #52878 needed it: the constructor under observation reads the process environment. Three deployments on one class path each reported their own OTEL_ variables and no other. Schedule exploration refuses such a deployment.",
  "title": "Give a public comparison's histories environment variables by deployment"
}
```
