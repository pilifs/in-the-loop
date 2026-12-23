# Preserve checkout paths and clean exits in the factory starter

The installed starter expanded shell syntax in the repository path and refused its own workspace. It now quotes the expected Git directory once at install time and writes through a unique temporary file. A help request whose reader closed the pipe used to exit 120 on the final flush. It now exits successfully. Both checks ran in isolated fixtures.

- [__main__.py](../../../../factory/__main__.py)
- [install.sh](../../../../factory/install.sh)
- [test_install.py](../../../../factory/test_install.py)

```json
{
  "evidence": {
    "factory/__main__.py": "7c7ba545e743122c7570bb18b3819844d558a20b70a31f6671f95bf3fab02b2a",
    "factory/install.sh": "bd7b44d27ca1d1012aff18aeb3b0c5298e572d2a07bf6ea3e508d48baecd9753",
    "factory/test_install.py": "9c3f3354e4272cb6930a034681ef6b1e6fefcdf38c71d7eeeb4fddb61830308d"
  },
  "id": "factory-starter-path",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "The installed starter expanded shell syntax in the repository path and refused its own workspace. It now quotes the expected Git directory once at install time and writes through a unique temporary file. A help request whose reader closed the pipe used to exit 120 on the final flush. It now exits successfully. Both checks ran in isolated fixtures.",
  "title": "Preserve checkout paths and clean exits in the factory starter"
}
```
