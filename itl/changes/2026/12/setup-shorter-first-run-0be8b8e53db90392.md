# Remove the shorter first run of a setup after a trial

On five Spring Boot cases it took 53 to 94 % of the time of the full builds, where a third was the limit, and missed files that two cases' tests load while they run. A setup keeps building both versions in its first run. The five trial setups stay valid.

- [template.py](../../../../jobs/template.py)
- [trial-results.md](../../../../verification/setups/setup-three-builds-trial/trial-results.md)

```json
{
  "evidence": {
    "jobs/template.py": "5747487e2d4c0b6bfa4c7dc62cef8e63cfaf5b691a09f0bc8f60b4a7cad771b3",
    "verification/setups/setup-three-builds-trial/trial-results.md": "aac6201dc37f310b390b562c5f13e9101f2a994e2405d364a6efee8aa83264f3"
  },
  "id": "setup-shorter-first-run",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "On five Spring Boot cases it took 53 to 94 % of the time of the full builds, where a third was the limit, and missed files that two cases' tests load while they run. A setup keeps building both versions in its first run. The five trial setups stay valid.",
  "title": "Remove the shorter first run of a setup after a trial"
}
```
