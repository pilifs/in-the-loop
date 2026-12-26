# Comparing registered answers across checker revisions

## The months output

The [first months job](../../verification/jobs/2026/12/26/20261226-155039-ask-merged-months-a5-months-57ccda79.json)
in `9cf25136eb48` ran its step successfully. It failed the output requirement. The
recipe replaced the word `months` twice, changing both the label and `--part months`.
It wrote `A5-merged` where the job promised `A5-months`. No answer in that work
directory counts in this comparison.

The [regression test](../../verification/experiments/merged-proofs/test_prepare.py)
ran on the issued recipe (SHA-256 `197601b3913607c125ca5b84060072501470c67ada3d738f320c2dcb66eee90a`).
It failed on the part argument. The [corrected recipe](../../verification/experiments/merged-proofs/prepare.py)
changes only the positional label. The same test passed with both ordinary and
step-checked tables as controls. An independent check of the 76 expanded commands
found one mismatch before the correction and none afterwards. The other four
manifests stayed byte-identical. The [record](../regressions/esc-e378f154e0314c4a807ed5a0a2b804fa.json)
keeps the first submission and its demonstration.
