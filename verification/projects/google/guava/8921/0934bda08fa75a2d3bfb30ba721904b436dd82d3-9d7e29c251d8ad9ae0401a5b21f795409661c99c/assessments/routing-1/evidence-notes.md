# Scope of the reassessment

The original lookup-timing question uses the exact Temurin 17.0.10+7 runtime. The upstream compiler was javac 25 and the original upstream tests ran on 17.0.21+9. The original cold-start identity check qualifies the landed side. Parent initialization stops at Class.forName in Throwables.getJla.

JDK Flight Recorder saw the caught `ClassNotFoundException` for `sun.misc.SharedSecrets` at the original Guava call on both revisions. A direct bootstrap lookup reproduced the exception. The same JVM found `String` in `java.base` and the legacy class in zero system modules. [Registered public lookup and image control](callers/bootstrap-lookup/public/comparison.json)

With the parent initializer recorded on that JVM, the native checker established the original terminal-identity predicate at depths 0–8. The target repeated the capture, checked the same initializer bytes and state, and ran the original independent controls at all nine depths. The extra startup premise belongs to this result. [Startup registration](bytecode-question.json) · [Target receipt](inspections/20261202-232002-pr-intake-routing-pa-guava-8921-9f406885/target/20261202T232958Z-eef753a2/result.json)

The first publication attempt stopped while recovering the empty `control-parent-jdk17.stderr` stream from the collector patch. The receipt records zero bytes and the SHA-256 of the empty string. Publication now recovers that exact value and verifies both the driver and verifier streams. [Original target execution](inspections/20261202-232002-pr-intake-routing-pa-guava-8921-9f406885/target/20261202T232958Z-eef753a2/records/execution.json)
