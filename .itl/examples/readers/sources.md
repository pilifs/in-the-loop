# Reading a citation in the Access sample

The public file is `loops/pelican-swarm-benchmark/access-study/ratings.csv`.
For an offline handoff take a copy as `ratings.csv`. In a citation like
`access:6#DIGEST`, 6 is the line number counting the header as 1.
The digest covers the entire CSV. This sample uses SHA-256
`95168211d0485541f5e85ecea089d274097669c092d5f17b72873310d1526e4a`.
Compare a copy with `sha256sum ratings.csv` and see the header and one
line with, for example, `sed -n '1p;6p' ratings.csv`.

* The first column identifies the pitch. A `sample/` ID cites the
  selection seed in the header. Each rating cites its own line.
* Each reviewer column records a request, two marks and the number of
  attempts, separated by dots. The first mark is for action and the
  second for condition. Either N yields N. YY and YX yield Y.
  Other combinations are unclear. An invalid request differs from
  choosing to skip even though both lead to scoring without a reason.
* A desk considers the bundled and separate ratings for two or three
  candidate pitches. It takes the first pair that differs on either
  mark, or the first pair if all match. `access/desk-v1` is this
  calculation. The sample order and alternating reviewer determine
  the candidates. The desk ID is a zero-based group number.
* Only the chosen pitch gets a chair record. The final two columns,
  `asked` and `chair`, record the chair's choice of whom to question
  and the chair's verdict. Two dashes mean the pitch had no panel.

The public table cannot establish what reached a provider or whether
one answer influenced another. Checking the inventory alone does not
verify the original file.
