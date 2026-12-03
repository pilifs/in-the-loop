# List preservation and delegate counts

At sizes 8, 32 and 128, the original public list view made 6, 30 and 126 single-element delegate removals on the parent. The landed implementation made one range removal and zero single removals at each size. The counting delegate is an instrumented subclass of the original ArrayList backing type. Uninstrumented nested views on both revisions agreed with the backing JSON after clearing, clearing an empty range and inserting through the cleared view.

These are operation counts for the registered ranges. General complexity, other histories and wall time remain open. [Original JVM observations](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/observations.json) · [Execution receipt](runs/20261203-121500-verification-intake-gson-3157-56c78a9a/execution.json)
