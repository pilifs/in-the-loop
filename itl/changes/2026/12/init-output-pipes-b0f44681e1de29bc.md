# Keep setup failures visible when a reader closes early

A command such as head can stop reading setup or help text without interrupting itl. A Python interpreter that stops reading the embedded program still fails setup, even if it exits zero. The interpreter's own nonzero status survives. The status report can now scan the hook index backwards without allocating a second list of event references.

- [catalog.rs](../../../../engine/cli/src/catalog.rs)
- [hooks.rs](../../../../engine/cli/src/events/hooks.rs)
- [inference.rs](../../../../engine/cli/src/inference.rs)
- [init.rs](../../../../engine/cli/src/init.rs)
- [main.rs](../../../../engine/cli/src/main.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)
- [payload.rs](../../../../engine/local/src/payload.rs)
- [snapshot.rs](../../../../engine/local/src/snapshot.rs)

```json
{
  "evidence": {
    "engine/cli/src/catalog.rs": "5321a8623000c40e4fc3ce2cc713493761fd021de9a5512b0fc1d5265a3cad3b",
    "engine/cli/src/events/hooks.rs": "d5cb4e3ff5564dc7604dba8403561d4fb1a89c15624fdaa0d2d7ee4d22d40fff",
    "engine/cli/src/inference.rs": "a3a8f3ff61cbcf6a2961afcccde5f69061fa5c9666b87431178b36f51037d41d",
    "engine/cli/src/init.rs": "af32773b8c830836571a32a48ace52391629fe44772b4b53a6008554823adc9e",
    "engine/cli/src/main.rs": "2749fe96ca762e180cf889f9c43da3c9f742493421fa21e821f375a3334956c0",
    "engine/cli/src/report.rs": "9e304f653aecf62f728f7f54c44ba8d49a57fea79f7fe61aeaf5b67e513bac62",
    "engine/cli/tests/adoption.rs": "0ac2bee89ba57400e672f652b1f1977c8ae1987378a4b9c2857131745ebb1bee",
    "engine/cli/tests/agents.rs": "3842355bf5cbe1ce4886e79923dd2cc8e8704ea2d8e2802397f5e8b216c6b2d7",
    "engine/local/src/payload.rs": "2d66d3287b703b8a4fb9fa623d5943e7d6e5316171bd01baa6048fa6fb3c150e",
    "engine/local/src/snapshot.rs": "eda1c75cf0ef17db7062e92f66ba3bd63c82b7c0dece78d1b03f8473907a3695"
  },
  "id": "init-output-pipes",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A command such as head can stop reading setup or help text without interrupting itl. A Python interpreter that stops reading the embedded program still fails setup, even if it exits zero. The interpreter's own nonzero status survives. The status report can now scan the hook index backwards without allocating a second list of event references.",
  "title": "Keep setup failures visible when a reader closes early"
}
```
