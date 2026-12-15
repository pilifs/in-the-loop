# Proof backlog · Stages 2 and 3

[Commission](../../briefs/accepted/proof-backlog-stages-2-3.md) · [Roster](proof-backlog-stages-2-3-roster.json) · [Setup handoff](proof-backlog-stages-2-3-setup.md) · [Campaign files](../../verification/experiments/proof-backlog-stages-2-3/)

## Intake

The [selection](../../verification/experiments/proof-backlog-stages-2-3/intake.py) found all 21 positions and 97 earlier questions or task bindings. A position can depend on several questions. The eight bounded tasks on 337 supply the historical bindings for the three induction contracts. R05 selects just the separate decoder's EOF task. Historical records and independent controls keep their own grades.

Stage 1 landed at `fc9826af6940186e6569e3241498938c276f5463`. The saved Stage 1 export at
`~/.cache/in-the-loop/review-tmp/proof-backlog-baseline.json` has SHA-256
`1fab262dfac540fbb52ff94e524382cc9390e82e9a7902408f440ea962872ce5`.
Its regeneration command is `python3 llm-dlc/tools/proof_backlog.py --json` at `2e151096ba73`.
The optimization at `e2939e233f5b` recorded identical output. The final hold reader at
`6421971b7258` supersedes the export for live protection. I read the saved export, rechecked
the relevant bindings and consulted that reader without repeating the census. The cited source
paths and their hashes in the roster refer to intake at `96e431841095`. No selected historical
folder changed between the export and intake. The grade remains the one earned by the original producer.

The [hold](dead-letter-holds.json) on Jackson Core #1698 belongs to its original batch assessment.
That reservation stays untouched. R01 uses the commission's separate, locked experiment on the
same caller. R02 follows `empty-builder-registered` revision 1. Its parent already has a qualified
refutation, so only JVM replay is due there. S11 follows `backlog-13-v1`.
Keep R01 q6 and q7, S07 #860.3 and S10 q5 (RC-2d1cca9756) separate from the primary claims.

The [setup](../../verification/setups/proof-backlog-stages-2-3/setup-record.md) used one pin job,
zero new preparation jobs and zero proof starts. Each project row links the actual collector
receipts and both ordered deployments. Test counts cover the pair. They cannot be split by side.
The Jackson BOM reconstructions are distinct. S04–S07 use the 15 digest-checked archives from
the earlier shell builds on Temurin 17, including both Guava deployments. They lack offline build
receipts. For S11 the later builds differ in UnsafeApi.class and only the resolution archives qualify.
The remaining seven numbered cases use their task-specific preparation and control recipes.

The first post-landing revision is `6efd28ed9cf3c2652f00f0de0dd421d4197ba21d`.
Its `lib/src` tree is `6747ff5bfd541ce1abebf9775e43b12f83cf6905` and its target reader tree is
`67e92aae9554bb659fc120be94b3274224b7e567`. Through intake only `lib/tests/costs.json` changed
under `lib`. Build job `20261215-092500-backlog-23-product-release-8d4f112d` on prepared
`f4e1a8e005ac8e49a1faf6e03b85444c31caa955` binds the runner executable before measurements.
