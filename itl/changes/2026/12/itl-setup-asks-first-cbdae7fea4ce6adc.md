# Setup asks the user before it changes their machine

The user decided on 2026-12-22 that an agent asks before it installs something that is missing, such as Rust, or changes the shell's settings. It says what that changes and offers to do it, or to let the user do it and start again. Setup should be interactive wherever it can be, so the list that itl init prints also asks agents to check with the user when they are not sure about a step.

- [init.rs](../../../../engine/cli/src/init.rs)
- [install.md](../../../../engine/install.md)

```json
{
  "evidence": {
    "engine/cli/src/init.rs": "ca6efae3361d1fb1193b35f625e1a38b6ed19b8ec424320bc52711c2939b1310",
    "engine/install.md": "ee114f7c02ccf5bd9041c363de7369782f305e22a2d49908e0b58796e182ffac"
  },
  "id": "itl-setup-asks-first",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "The user decided on 2026-12-22 that an agent asks before it installs something that is missing, such as Rust, or changes the shell's settings. It says what that changes and offers to do it, or to let the user do it and start again. Setup should be interactive wherever it can be, so the list that itl init prints also asks agents to check with the user when they are not sure about a step.",
  "title": "Setup asks the user before it changes their machine"
}
```
