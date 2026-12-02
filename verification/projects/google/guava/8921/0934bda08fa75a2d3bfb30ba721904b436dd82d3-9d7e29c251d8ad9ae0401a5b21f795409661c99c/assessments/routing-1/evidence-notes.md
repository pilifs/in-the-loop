# Scope of the reassessment

The original lookup-timing question uses the exact Temurin 17.0.10+7 runtime. The upstream compiler was javac 25 and the original upstream tests ran on 17.0.21+9. The separate strict bounded identity receipt qualifies only the landed side. Parent initialization stops at Class.forName in Throwables.getJla.

JDK Flight Recorder saw the caught `ClassNotFoundException` for `sun.misc.SharedSecrets` at the original Guava call on both revisions. A direct bootstrap lookup reproduced the exception. The same JVM found `String` in `java.base` and the legacy class in zero system modules. [Registered public lookup and image control](callers/bootstrap-lookup/public/comparison.json)
