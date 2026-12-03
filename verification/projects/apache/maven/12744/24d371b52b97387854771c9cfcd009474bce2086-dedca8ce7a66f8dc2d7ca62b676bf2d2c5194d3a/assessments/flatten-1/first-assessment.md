# Consumer POM flattening on the original Maven revisions

The default producer emitted identical POM bytes on both revisions. The pinned Features.consumerPomFlatten implementation defaults to false. This assessment keeps the original fixture, both CLI distributions, local sentinels, Maven 3 control and consumer. It sets only the producer property to true.

The PR description predicts that the nonmatch survives. The changed non-POM transform predicts that it disappears on landed, that the plain sentinel is available, and that the mixed profile retains its JDK gate. Both forecasts precede this run.

[First default-mode result](../../first-measurement.md) · [Registered claims](plan.json)
