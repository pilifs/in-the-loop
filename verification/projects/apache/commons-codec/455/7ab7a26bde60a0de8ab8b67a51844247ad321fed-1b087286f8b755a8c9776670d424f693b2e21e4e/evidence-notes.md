# The uniform short-input property

The same independent byte oracle checked the empty array, every single byte and every ordered byte pair. All 65,793 parent calls disagreed. The empty non-null input alone refutes the parent property because it returned null. All 65,793 landed results matched. The lenient and three-byte controls passed on both revisions. [Exhaustive original JVM observations](runs/20261203-121500-verification-intake-commons-codec-455-cebaa876/observations.json)

The first strict attempt on landed stopped at the JDK uppercase conversion inside the original hex encoder. The parent checker withheld a candidate that depends on the JVM assertion setting. [Parent checker](runs/20261203-121500-verification-intake-commons-codec-455-cebaa876/native-parent.json) · [Landed checker](runs/20261203-121500-verification-intake-commons-codec-455-cebaa876/native-fix.json)
