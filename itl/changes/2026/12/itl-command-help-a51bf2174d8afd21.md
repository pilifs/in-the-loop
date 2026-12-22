# Explain every itl command with --help

Most itl commands answered --help with an error, and two of them did real work: itl demo --help created a folder named --help, and itl python --help wrote a file into it. itl COMMAND --help, itl COMMAND -h and itl help COMMAND now print the part of the help text about that command, before anything runs. A flag after -- still belongs to the recorded program. One test asks every command in the help text and checks that nothing is written.

- [main.rs](../../../../engine/cli/src/main.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/src/main.rs": "3b51bcd7ea2b6dd0a54904509f5643ee5e72faaf48c013b73ac3f26e63da5502",
    "engine/cli/tests/adoption.rs": "b152b77a7f679b4ba62f4254ae1e87079fdf192085e88fa67b21ecef5399d31b"
  },
  "id": "itl-command-help",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Most itl commands answered --help with an error, and two of them did real work: itl demo --help created a folder named --help, and itl python --help wrote a file into it. itl COMMAND --help, itl COMMAND -h and itl help COMMAND now print the part of the help text about that command, before anything runs. A flag after -- still belongs to the recorded program. One test asks every command in the help text and checks that nothing is written.",
  "title": "Explain every itl command with --help"
}
```
