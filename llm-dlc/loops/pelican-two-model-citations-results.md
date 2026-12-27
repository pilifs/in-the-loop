# What changed after two models marked a condition kept?

The [editor's comparison](../../.itl/projects/pelican/jury.md#which-two-model-citations-need-a-correction)
starts with 369 first-reading citations. On rereading, 273 have two
more explicit Ys, and ten have a gap without a conflict. Of the other
86, 60 have X without N, 24 have N without X and two have both.
X means the reader saw no explicit condition. Only N reports a loss.

Run the [offline check](../../.itl/tests/verify_jury.py) at the checkout root.

```sh
python3 -I -S -B .itl/tests/verify_jury.py --citations
python3 -I -S -B .itl/tests/verify_jury.py --citations 590
```

[Pitch 590](../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L591)
started with YY from each model. Haiku then recorded YX and Luna YN.
The first report stands. An account covering both readings must mention
the disagreement.

The [earlier exercise](pelican-provisional-results.md) supplies 12 gains.
Adding them to 283 retained citations gives 295, a net fall of 74.
The check compared all five lists to the public marks. Exchanging the
duplicates on 1 and 508 in memory exchanged the two decisions and their
cited cells, preserving counts and overall yeses. The unchanged projector
rejected that copy. No reader trial was run.
