# Checking ordinary peer receive

## First review

Review of `b2dca422f249e939a9d7c8a77015f30b573bfd56` found the following
failures in disposable Pairs histories. Each [receive test](../../factory/test_pair_receive.py)
uses the existing journal fixture and invented participants.

| First observation | Control |
| --- | --- |
| An authorized replacement could read advice but lost the partner's handoff. The partner saw a broken assignment. | Replace a reviewer and then a worker. Inspect both views, old access and the unconfirmed report. |
| A moving partner hid the whole round under a generic lookup error. | Compare the handoff before and during a partner move, and refuse collection by the moving participant. |
| A checkpoint note arriving during a one-second watch remained invisible until another call. | Use a one-second watch with a checkpoint arrival during sleep and compare with a quiet watch. |
| An initial invalid assignment and a replacement during a watch both appeared as an interrupted watch. | Compare a missing seat and a verified recipient whose session changes while waiting. |
| The next wait missed status and writer changes that happened after a quiet timeout. | Change a partner's report or confirmed inclusion between quiet watches and keep an equivalent repeat quiet. |

## Comparison on the submitted implementation

All five new controls failed on the first submission in
`21a4d26a00144e7f8a5df7adbe512426`. The same controls passed on the
correction in `505e26251f98433ca7a19d9e8381f01e`. The existing argument
check passed in both runs. The eight earlier journal checks had passed
in `94eef89a8142456dbf0b846ca78fa5f6` and now remained excluded by the
timing filter. See the [command guide](../../factory/pair-receive.md)
for the reported gaps and the limit on the final observation.
