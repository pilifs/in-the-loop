# First assessment

[MNG-8287] Dependencies should always use consumer pom

Parent `24d371b52b97387854771c9cfcd009474bce2086` and landed `dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a`.

The source-only classifier recorded the following questions before measurement. [Frozen source and packaging evidence](routing.json)

- What does the change to shipped-runtime mean for callers of the shipped API? Consumer: callers of the shipped API. Method: `controlled-schedule`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.
- Which source contract or test invocation changed? Consumer: upstream test authors. Method: `pinned-source`.

## Guided registration

For nonmatching packaging the PR description predicts profile retention, whereas the landed source predicts removal. A plain match contributes its dependency and a mixed match retains its JDK gate.

One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies. Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Independent control. An unconditional dependency must resolve from the same local repository on the older consumer.

Falsifier. Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Evidence ceiling. Observed serialization and resolution can decide predictions. Only the maintainer can resolve intended retention versus removal.

The caller author had read the evaluator notes and setup decisions. The isolated classifier saw upstream sources and packaging.
