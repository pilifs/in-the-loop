# Scope of the reassessment

The original JVM selected the VarHandle reader on both revisions. The method-entry and class-provider receipts identify that reader on the four valid-input FarmHash histories.

A separate class-file check inspected the two landed fallback readers over 153 array-length and starting-position combinations each. Both selected the range-error block on 108 short tails and the native-read block on 45 complete words. The check stops at the call boundary. Public selection of those fallbacks and the result of executing their native operation remain open. [Registered branch check](bytecode-question.json)
