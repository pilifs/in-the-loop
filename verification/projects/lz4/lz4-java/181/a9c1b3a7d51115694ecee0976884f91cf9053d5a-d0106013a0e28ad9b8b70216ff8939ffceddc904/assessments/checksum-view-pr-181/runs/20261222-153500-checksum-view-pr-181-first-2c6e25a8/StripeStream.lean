/-!
# A 32-bit stripe checksum read as a stream

The scalar definition follows the XXH32 algorithm description: four accumulators over complete
16-byte stripes, convergence, the input length, the remaining words and bytes, and the final mix.
The stream machine consumes one byte at a time. The theorems say that every partition of the
input leaves the same state, that the stream's digest is the scalar digest, and where a
finalizer that tests the total length instead of the folded-stripe flag still agrees.
-/

namespace StripeStream
abbrev Word := BitVec 32
abbrev Byte := BitVec 8

def P1 : Word := 0x9e3779b1
def P2 : Word := 0x85ebca77
def P3 : Word := 0xc2b2ae3d
def P4 : Word := 0x27d4eb2f
def P5 : Word := 0x165667b1

/-- Rotation as the algorithm description writes it. -/
def rotl (x : Word) (r : Nat) : Word := (x <<< r) ||| (x >>> (32 - r))

/-- A little-endian 32-bit read of four bytes. -/
def le32 (a b c d : Byte) : Word :=
  a.zeroExtend 32 ||| (b.zeroExtend 32 <<< 8) ||| (c.zeroExtend 32 <<< 16) ||| (d.zeroExtend 32 <<< 24)

def round (acc w : Word) : Word := rotl (acc + w * P2) 13 * P1

structure Lanes where
  a : Word
  b : Word
  c : Word
  d : Word

def seeded (seed : Word) : Lanes := ⟨seed + P1 + P2, seed + P2, seed, seed - P1⟩

def wordAt (xs : List Byte) (i : Nat) : Word :=
  le32 (xs.getD i 0) (xs.getD (i + 1) 0) (xs.getD (i + 2) 0) (xs.getD (i + 3) 0)

/-- One complete stripe: each lane takes its own word. -/
def stripe (l : Lanes) (xs : List Byte) : Lanes :=
  ⟨round l.a (wordAt xs 0), round l.b (wordAt xs 4), round l.c (wordAt xs 8), round l.d (wordAt xs 12)⟩

/-- The scalar definition consumes complete stripes while sixteen bytes remain. -/
def stripes (l : Lanes) (xs : List Byte) : Lanes × List Byte :=
  if 16 ≤ xs.length then stripes (stripe l (xs.take 16)) (xs.drop 16) else (l, xs)
termination_by xs.length
decreasing_by simp; omega

def converge (l : Lanes) : Word := rotl l.a 1 + rotl l.b 7 + rotl l.c 12 + rotl l.d 18

def tailWord (h : Word) (a b c d : Byte) : Word := rotl (h + le32 a b c d * P3) 17 * P4
def tailByte (h : Word) (a : Byte) : Word := rotl (h + a.zeroExtend 32 * P5) 11 * P1

/-- The remaining input: four-byte words first, then single bytes. -/
def consume (h : Word) : List Byte → Word
  | a :: b :: c :: d :: rest => consume (tailWord h a b c d) rest
  | a :: rest => consume (tailByte h a) rest
  | [] => h

def avalanche (h : Word) : Word :=
  let x := (h ^^^ (h >>> 15)) * P2
  let y := (x ^^^ (x >>> 13)) * P3
  y ^^^ (y >>> 16)

/-- Scalar digest of a whole input, with the length test of the algorithm description. -/
def oneShot (xs : List Byte) (seed : Word) : Word :=
  let s := stripes (seeded seed) xs
  let h := if 16 ≤ xs.length then converge s.1 else seed + P5
  avalanche (consume (h + BitVec.ofNat 32 xs.length) s.2)

/-! ## The stream machine -/

structure Core where
  lanes : Lanes
  folded : Bool
  tail : List Byte

/-- One byte joins the live tail. The sixteenth folds the stripe and empties the tail. -/
def push (s : Core) (v : Byte) : Core :=
  if (s.tail ++ [v]).length = 16 then ⟨stripe s.lanes (s.tail ++ [v]), true, []⟩
  else ⟨s.lanes, s.folded, s.tail ++ [v]⟩

structure State where
  seed : Word
  core : Core
  total : Nat

def start (seed : Word) : State := ⟨seed, ⟨seeded seed, false, []⟩, 0⟩
def update (s : State) (xs : List Byte) : State := ⟨s.seed, xs.foldl push s.core, s.total + xs.length⟩
def reset (s : State) : State := start s.seed

/-- The digest read through the folded-stripe flag. -/
def value (s : State) : Word :=
  let h := if s.core.folded then converge s.core.lanes else s.seed + P5
  avalanche (consume (h + BitVec.ofNat 32 s.total) s.core.tail)

/-- The same read with the third lane where no stripe has been folded. -/
def laneValue (s : State) : Word :=
  let h := if s.core.folded then converge s.core.lanes else s.core.lanes.c + P5
  avalanche (consume (h + BitVec.ofNat 32 s.total) s.core.tail)

/-- A read that tests a 64-bit running total against sixteen. -/
def totalValue (s : State) : Word :=
  let h := if 16 ≤ s.total then converge s.core.lanes else s.seed + P5
  avalanche (consume (h + BitVec.ofNat 32 s.total) s.core.tail)

/-- A read that tests whether the signed 32-bit total is greater than sixteen. -/
def lengthValue (s : State) : Word :=
  let h := if BitVec.slt 16 (BitVec.ofNat 32 s.total) then converge s.core.lanes else s.core.lanes.c + P5
  avalanche (consume (h + BitVec.ofNat 32 s.total) s.core.tail)

/-! ## Every partition leaves the same state -/

theorem update_append (s : State) (xs ys : List Byte) :
    update (update s xs) ys = update s (xs ++ ys) := by
  simp [update, List.foldl_append, Nat.add_assoc]

theorem all_partitions (s : State) (parts : List (List Byte)) :
    parts.foldl update s = update s parts.flatten := by
  induction parts generalizing s with
  | nil => simp [update]
  | cons xs rest ih => simp [ih, update_append]

/-! ## The byte machine is the stripe scan -/

theorem short_fold (l : Lanes) (f : Bool) (xs t : List Byte) (h : t.length + xs.length < 16) :
    xs.foldl push ⟨l, f, t⟩ = ⟨l, f, t ++ xs⟩ := by
  induction xs generalizing t with
  | nil => simp
  | cons v rest ih =>
    have step : push ⟨l, f, t⟩ v = ⟨l, f, t ++ [v]⟩ := by
      have : t.length ≠ 15 := by simp at h; omega
      simp [push, this]
    rw [List.foldl_cons, step, ih (t ++ [v]) (by simp at h ⊢; omega)]
    simp

theorem full_fold (l : Lanes) (f : Bool) (t : List Byte) (h : t.length = 16) :
    t.foldl push ⟨l, f, []⟩ = ⟨stripe l t, true, []⟩ := by
  have ne : t ≠ [] := by intro e; simp [e] at h
  have split := List.dropLast_concat_getLast ne
  have len : t.dropLast.length = 15 := by simp [h]
  rw [← split, List.foldl_append, short_fold l f t.dropLast [] (by simp [len])]
  simp [push, len]

theorem fold_stripes (xs : List Byte) (l : Lanes) (f : Bool) :
    xs.foldl push ⟨l, f, []⟩ = ⟨(stripes l xs).1, f || decide (16 ≤ xs.length), (stripes l xs).2⟩ := by
  induction l, xs using stripes.induct generalizing f with
  | case1 l xs h ih =>
    have split : xs.take 16 ++ xs.drop 16 = xs := List.take_append_drop 16 xs
    have len : (xs.take 16).length = 16 := by simp; omega
    rw [stripes, ite_eq_left h]
    conv => lhs; rw [← split, List.foldl_append, full_fold l f _ len, ih true]
    simp [h]
  | case2 l xs h =>
    rw [stripes, ite_eq_right h]
    have := short_fold l f xs [] (by simp; omega)
    simp [this, h]

/-- One update from any state with a short live tail: scan the tail followed by the new bytes. -/
theorem update_scan (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (t xs : List Byte) (h : t.length < 16) :
    update ⟨seed, ⟨l, f, t⟩, total⟩ xs =
      ⟨seed, ⟨(stripes l (t ++ xs)).1, f || decide (16 ≤ (t ++ xs).length), (stripes l (t ++ xs)).2⟩,
        total + xs.length⟩ := by
  have live : (⟨l, f, t⟩ : Core) = t.foldl push ⟨l, f, []⟩ := by
    rw [short_fold l f t [] (by simpa using h)]; simp
  simp only [update]
  rw [live, ← List.foldl_append, fold_stripes]

/-! ## The stream digest is the scalar digest -/

theorem stream_state (xs : List Byte) (seed : Word) :
    update (start seed) xs =
      ⟨seed, ⟨(stripes (seeded seed) xs).1, decide (16 ≤ xs.length), (stripes (seeded seed) xs).2⟩, xs.length⟩ := by
  simp [update, start, fold_stripes]

theorem stream_digest (parts : List (List Byte)) (seed : Word) :
    value (parts.foldl update (start seed)) = oneShot parts.flatten seed := by
  rw [all_partitions, stream_state]
  simp [value, oneShot]

/-- A reset forgets the lanes, the flag, the total and the tail of any earlier state. -/
theorem reset_digest (before : State) (parts : List (List Byte)) :
    value (parts.foldl update (reset before)) = oneShot parts.flatten before.seed :=
  stream_digest parts before.seed

theorem folded_iff_length (xs : List Byte) (seed : Word) :
    (update (start seed) xs).core.folded = decide (16 ≤ xs.length) ∧ (update (start seed) xs).total = xs.length := by
  simp [stream_state]

/-- Below one stripe the lanes still hold their seeded values, so the third lane is the seed. -/
theorem lane_state (xs : List Byte) (seed : Word) :
    laneValue (update (start seed) xs) = oneShot xs seed := by
  rw [stream_state]
  by_cases h : 16 ≤ xs.length
  · simp [laneValue, oneShot, h]
  · have short : stripes (seeded seed) xs = (seeded seed, xs) := by rw [stripes]; simp [h]
    simp only [laneValue, oneShot, short]
    simp [h, seeded]

theorem lane_digest (parts : List (List Byte)) (seed : Word) :
    laneValue (parts.foldl update (start seed)) = oneShot parts.flatten seed := by
  rw [all_partitions]; exact lane_state _ seed

theorem total_digest (parts : List (List Byte)) (seed : Word) :
    totalValue (parts.foldl update (start seed)) = oneShot parts.flatten seed := by
  rw [all_partitions, stream_state]
  simp [totalValue, oneShot]

theorem signed_test (n : Nat) (small : n < 2 ^ 31) :
    BitVec.slt 16 (BitVec.ofNat 32 n) = decide (16 < n) := by
  have m : n % 4294967296 = n := Nat.mod_eq_of_lt (by omega)
  have i : (BitVec.ofNat 32 n).toInt = n := by
    rw [BitVec.toInt_eq_toNat_cond]
    simp [m]
    omega
  simp [BitVec.slt, i]
  omega

/-- The signed length test agrees away from exactly one stripe, below the signed range. -/
theorem length_test_state (xs : List Byte) (seed : Word) (ne : xs.length ≠ 16) (small : xs.length < 2 ^ 31) :
    lengthValue (update (start seed) xs) = oneShot xs seed := by
  have key := lane_state xs seed
  rw [stream_state] at key ⊢
  have same : decide (16 < xs.length) = decide (16 ≤ xs.length) := by
    by_cases h : 16 ≤ xs.length <;> simp [h] <;> omega
  simp only [lengthValue, laneValue, signed_test _ small, same] at key ⊢
  exact key

theorem length_test_digest (parts : List (List Byte)) (seed : Word)
    (ne : parts.flatten.length ≠ 16) (small : parts.flatten.length < 2 ^ 31) :
    lengthValue (parts.foldl update (start seed)) = oneShot parts.flatten seed := by
  rw [all_partitions]; exact length_test_state _ seed ne small

/-! ## Registered vectors and the boundary -/

/-- Byte `i` of the registered payload. -/
def payload (n : Nat) : List Byte := (List.range n).map fun i => BitVec.ofNat 8 (0x80 + 73 * i)

theorem stream_scalar (xs : List Byte) (seed : Word) : oneShot xs seed = value (update (start seed) xs) := by
  have := stream_digest [xs] seed
  simpa using this.symm

/-- The official empty-input vector at seed zero. -/
theorem empty_vector : oneShot [] 0 = 0x02cc5d05 := by
  rw [stream_scalar]; decide

/-- At exactly one stripe the scalar digest and the signed length test differ on the registered payload. -/
theorem boundary_vector :
    oneShot (payload 16) 0 = 0xf4379fd5 ∧ lengthValue (update (start 0) (payload 16)) = 0x7e130e81 := by
  rw [stream_scalar]; decide

theorem neighbour_vectors :
    oneShot (payload 15) 0 = 0xd42dac75 ∧ oneShot (payload 17) 0 = 0x7b6fd715 := by
  rw [stream_scalar, stream_scalar]; decide

end StripeStream
