# Scope of the reassessment

The original lookup-timing question uses the exact Temurin 17.0.10+7 runtime. The upstream compiler was javac 25 and the original upstream tests ran on 17.0.21+9. The separate strict bounded identity receipt qualifies only the landed side. Parent initialization stops at Class.forName in Throwables.getJla.
