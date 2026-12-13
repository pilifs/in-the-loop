import FrameInduction

namespace AttemptCheck
open FrameInduction

/-- Attempt-local entry wrapper for Lucene FrameInduction (same basename Check.lean as H4). -/
def sampleEntry : Entry := ⟨(0x01020304 : Word), (0x0000007f : Word)⟩

theorem sampleRoundTrip : readEntry false false (emit false false sampleEntry ++ []) = some (sampleEntry, []) :=
  record_suffix false false false sampleEntry []
end AttemptCheck
