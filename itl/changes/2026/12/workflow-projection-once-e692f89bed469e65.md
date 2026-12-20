# Project a workflow journal once for itl inference, and end quietly when its reader leaves

itl inference takes 21 to 26% less on a workflow journal of 2,000 to 32,000 steps (282 to 223 ms at 8,000) and itl impact 4 to 12% less: the standard view keeps one table where it kept two, the workflow projection hashes its lookups and hands its view back (Workflow::at_with_view), and inference builds only the rows it prints, through one buffer. With a reader that has left it exits 0 where it panicked. The view agrees with the one before on 9,000,000 generated records; 74 and twice 655 commands print the same bytes from both binaries.

- [inference.rs](../../../../engine/cli/src/inference.rs)
- [queries.rs](../../../../engine/cli/tests/queries.rs)
- [view.rs](../../../../engine/standard/src/view.rs)
- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [pick.rs](../../../../engine/standard/src/workflow/pick.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/cli/src/inference.rs": "003652597839bf95ea11a7cc529b1cba97be0c256c63540588ccbd994173baf1",
    "engine/cli/tests/queries.rs": "02ffc765068453d1fddec887faf26aff556183d8d2500806d80d01d1f8a4cb37",
    "engine/standard/src/view.rs": "2fc924479756ef72c817f66ee581e5d61ad091bbc3af989f8cfffb7d530a62ca",
    "engine/standard/src/workflow.rs": "dc43bc5a94104488c681d57c7657b04fec95de2f33bfabf681b06eb1e6b853bf",
    "engine/standard/src/workflow/pick.rs": "05720ac874ccf2337f3f751add9bc8f862e9df1a05247543bf43fafa7503d556",
    "engine/standard/tests/observations.rs": "87ce182bb27e253eabbe469e49565e4b6785d6583b51415758a1da36a03f7987",
    "llm-dlc/loops/events-review-refactor-results.md": "5c8761d864165cac10dc2026cf42927fd1f3ff0403cb29b0a1cfaf673be11862"
  },
  "id": "workflow-projection-once",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl inference takes 21 to 26% less on a workflow journal of 2,000 to 32,000 steps (282 to 223 ms at 8,000) and itl impact 4 to 12% less: the standard view keeps one table where it kept two, the workflow projection hashes its lookups and hands its view back (Workflow::at_with_view), and inference builds only the rows it prints, through one buffer. With a reader that has left it exits 0 where it panicked. The view agrees with the one before on 9,000,000 generated records; 74 and twice 655 commands print the same bytes from both binaries.",
  "title": "Project a workflow journal once for itl inference, and end quietly when its reader leaves"
}
```
