# A command prints a diagnostic and throws

For Spring Boot #51505, catching the exception alone hid the diagnostic. Capture standard output as bytes, the full exception chain, and the existence or digest of the destination in one invocation. The T05.4 parent printed 31 bytes, threw an IllegalStateException with an UnknownOptionException cause, and left the destination absent. The fix wrote the manifest-selected member. Compare file contents by SHA-256 so line endings and trailing bytes count. [Prediction](../../../../../merged-pr-links/t01-t10/t05-effects/comparison.json) · [Cold replay](../../../../../storage/current-drive/spring-replay.json)

For another command that may touch the filesystem, record the pre-call state as well. T06 (#50194) needs to distinguish whether a path exists from whether it is a directory. The T05 caller supplies the observation method. T06 supplies its own expected path and type. [T06 measurement](../../../../../merged-pr-links/t01-t10/measurements/T06.json)

The first parent caller exited 1 and left the comparison open. The subsequent paired receipt matched both sides. [First attempt](../../../../../results/2026/11/29/20261129-214500-boot-t-public-t05-d69d49b0/result.json) · [Paired replay](../../../../../results/2026/12/01/20261201-023714-replay-the-t05-4-stdout-exception-and-fi/result.json)
