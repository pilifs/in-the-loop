"""Emit the word forms the transition checker compares, as a Lean module over the stream model.

Each statement's left side is rendered from the same `Shapes` and `Words` the checker builds its
expected terms with, so the kernel checks the form the bytecode was held to. The first group states
the rewrites `Words` applies while it builds a term. Run with `--recipe` for the registration.
"""
import json
import sys

from stream_machine import Words
from stripe_relation import P5, Shapes


class Named(Shapes):
    """The same compositions as `Shapes`, written with the model's function names."""

    def __init__(self):
        pass

    def tail_word(self, h, a, b, c, d):
        return f"(tailWord {h} {a} {b} {c} {d})"

    def tail_byte(self, h, a):
        return f"(tailByte {h} {a})"

    def stripe(self, lanes, xs):
        return f"(stripe {lanes} [{', '.join(xs)}])"

WORDS = ["a", "b", "c", "d", "h", "acc", "w", "seed", "start", "count"]
MODEL = [
    ("fold_stripes", "∀ (xs : List Byte) (l : Lanes) (f : Bool), xs.foldl push ⟨l, f, []⟩ = "
     "⟨(stripes l xs).1, f || decide (16 ≤ xs.length), (stripes l xs).2⟩"),
    ("update_scan", "∀ (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (t xs : List Byte), t.length < 16 → "
     "update ⟨seed, ⟨l, f, t⟩, total⟩ xs = ⟨seed, ⟨(stripes l (t ++ xs)).1, f || decide (16 ≤ (t ++ xs).length), "
     "(stripes l (t ++ xs)).2⟩, total + xs.length⟩"),
    ("all_partitions", "∀ (s : State) (parts : List (List Byte)), parts.foldl update s = update s parts.flatten"),
    ("stream_digest", "∀ (parts : List (List Byte)) (seed : Word), "
     "value (parts.foldl update (start seed)) = oneShot parts.flatten seed"),
    ("reset_digest", "∀ (before : State) (parts : List (List Byte)), "
     "value (parts.foldl update (reset before)) = oneShot parts.flatten before.seed"),
    ("folded_iff_length", "∀ (xs : List Byte) (seed : Word), (update (start seed) xs).core.folded = "
     "decide (16 ≤ xs.length) ∧ (update (start seed) xs).total = xs.length"),
    ("lane_digest", "∀ (parts : List (List Byte)) (seed : Word), "
     "laneValue (parts.foldl update (start seed)) = oneShot parts.flatten seed"),
    ("total_digest", "∀ (parts : List (List Byte)) (seed : Word), "
     "totalValue (parts.foldl update (start seed)) = oneShot parts.flatten seed"),
    ("length_test_digest", "∀ (parts : List (List Byte)) (seed : Word), parts.flatten.length ≠ 16 → "
     "parts.flatten.length < 2 ^ 31 → lengthValue (parts.foldl update (start seed)) = oneShot parts.flatten seed"),
    ("empty_vector", "oneShot [] 0 = 0x02cc5d05"),
    ("boundary_vector", "oneShot (payload 16) 0 = 0xf4379fd5 ∧ "
     "lengthValue (update (start 0) (payload 16)) = 0x7e130e81"),
    ("neighbour_vectors", "oneShot (payload 15) 0 = 0xd42dac75 ∧ oneShot (payload 17) 0 = 0x7b6fd715"),
]
ARITH = "apply BitVec.eq_of_toNat_eq"
# name, binders, statement, proof. The first ten names are those of Words.RULES; `unit_laws` are the
# operations with a zero that `Words.op` leaves out of a term.
RULES = [
    ("byte_mask", "", "∀ b : Byte, (b.signExtend 32) &&& (0x000000ff : BitVec 32) = b.zeroExtend 32", "decide"),
    ("byte_store", "", "∀ b : Byte, (b.signExtend 32).setWidth 8 = b", "decide"),
    ("long_byte_mask", "", "∀ b : Byte, (b.signExtend 64) &&& (0x00000000000000ff : BitVec 64) = b.zeroExtend 64",
     "decide"),
    ("sign_twice", "", "∀ b : Byte, (b.signExtend 32).signExtend 64 = b.signExtend 64", "decide"),
    ("unsigned_widening", "(h : Word)",
     "(h.signExtend 64) &&& (0x00000000ffffffff : BitVec 64) = h.zeroExtend 64",
     ARITH + "\n  have e : (0x00000000ffffffff : BitVec 64).toNat = 2^32 - 1 := by decide\n"
     "  rw [BitVec.toNat_and, e, Nat.and_two_pow_sub_one_eq_mod, BitVec.toNat_signExtend]\n"
     "  have := h.isLt\n  by_cases m : h.msb <;> simp [m] <;> omega"),
    ("long_count", "(h : Word) (t : BitVec 64)", "((h.signExtend 64) + t).setWidth 32 = h + t.setWidth 32",
     ARITH + "\n  simp [BitVec.toNat_signExtend]\n  have := h.isLt\n  have := t.isLt\n"
     "  by_cases m : h.msb <;> simp [m] <;> omega"),
    ("low_mask", "(x : BitVec 64)", "(x &&& (0x00000000ffffffff : BitVec 64)).setWidth 32 = x.setWidth 32",
     ARITH + "\n  have e : (0x00000000ffffffff : BitVec 64).toNat = 2^32 - 1 := by decide\n"
     "  simp only [BitVec.toNat_setWidth, BitVec.toNat_and, e, Nat.and_two_pow_sub_one_eq_mod]\n  omega"),
    ("low_or", "(x y : BitVec 64)", "(x ||| y).setWidth 32 = x.setWidth 32 ||| y.setWidth 32",
     "simp [BitVec.setWidth_or]"),
    ("low_shift", "(x : BitVec 64) (k : Nat)", "(x <<< k).setWidth 32 = x.setWidth 32 <<< k",
     "ext i hi\n  simp [BitVec.getElem_setWidth]"),
    ("low_zext", "(b : Byte)", "(b.zeroExtend 64).setWidth 32 = b.zeroExtend 32",
     "ext i hi\n  simp [BitVec.getElem_setWidth]"),
    ("count_width", "(n : Nat)", "(BitVec.ofNat 64 n).setWidth 32 = BitVec.ofNat 32 n",
     ARITH + "\n  simp"),
    ("count_step", "(t n : Nat)", "BitVec.ofNat 32 (t + n) = BitVec.ofNat 32 t + BitVec.ofNat 32 n",
     "simp [BitVec.ofNat_add]"),
    *[(f"unit_laws_{bits}", f"(x : BitVec {bits})",
       "x + 0 = x ∧ x - 0 = x ∧ (x ||| 0) = x ∧ (x ^^^ 0) = x ∧ x <<< 0 = x ∧ x >>> 0 = x ∧ "
       "x.sshiftRight 0 = x ∧ 0 + x = x ∧ (0 ||| x) = x ∧ (0 ^^^ x) = x", "simp") for bits in (32, 64)],
    ("widening_differs", "",
     "(0x80000000 : BitVec 32).signExtend 64 ≠ (0x80000000 : BitVec 32).zeroExtend 64", "decide"),
]
READS = [
    ("lane_read", "laneValue", "if f then converge l else l.c + P5"),
    ("flag_read", "value", "if f then converge l else seed + P5"),
    ("total_read", "totalValue", "if 16 ≤ total then converge l else seed + P5"),
    ("length_read", "lengthValue",
     "if BitVec.slt 16 (BitVec.ofNat 32 total) then converge l else l.c + P5"),
]


def shapes():
    """(name, binders, left, right) for each word form of the checker."""
    w = Words()
    s = Shapes(w)
    v = {n: w.var(n) for n in WORDS}
    x = [w.var(f"b{i}", 8) for i in range(16)]
    tail = [w.var(f"t{i}", 8) for i in range(15)]
    lean = lambda term: w.lean(term, 32)
    rows = [
        ("rotation", "(h : Word)", lean(s.rotl(v["h"], 13)), "h.rotateLeft 13"),
        ("load_shape", "(b0 b1 b2 b3 : Byte)", lean(s.le32(*x[:4])), "le32 b0 b1 b2 b3"),
        ("round_shape", "(acc w : Word)", lean(s.round(v["acc"], v["w"])), "round acc w"),
        ("stripe_shape", "(l : Lanes) (" + " ".join(f"b{i}" for i in range(16)) + " : Byte)",
         "stripe l [" + ", ".join(f"b{i}" for i in range(16)) + "]",
         "⟨" + ", ".join(f"round l.{lane} (le32 b{4 * i} b{4 * i + 1} b{4 * i + 2} b{4 * i + 3})"
                         for i, lane in enumerate("abcd")) + "⟩"),
        ("seeded_shape", "(seed : Word)",
         "(⟨" + ", ".join(lean(t) for t in s.seeded(v["seed"])) + "⟩ : Lanes)", "seeded seed"),
        ("converge_shape", "(a b c d : Word)", lean(s.converge([v[n] for n in "abcd"])), "converge ⟨a, b, c, d⟩"),
        ("unfolded_shape", "(seed : Word)", lean(s.o("add", v["seed"], P5)), "seed + P5"),
        ("tail_word_shape", "(h : Word) (b0 b1 b2 b3 : Byte)", lean(s.tail_word(v["h"], *x[:4])),
         "tailWord h b0 b1 b2 b3"),
        ("tail_byte_shape", "(h : Word) (b0 : Byte)", lean(s.tail_byte(v["h"], x[0])), "tailByte h b0"),
        ("avalanche_shape", "(h : Word)", lean(s.avalanche(v["h"])), "avalanche h"),
    ]
    # How the checker composes the forms above is how the model recurses: the same Python loop writes both.
    named = Named()
    for k in range(16):
        names = [f"t{i}" for i in range(k)]
        rows.append((f"consume_shape_{k}", "(h : Word)" + (f" ({' '.join(names)} : Byte)" if k else ""),
                     "consume h [" + ", ".join(names) + "]", named.consume("h", names)))
    for k in (16, 17, 32, 33):
        names = [f"x{i}" for i in range(k)]
        lanes, rest = named.stripes("l", names)
        rows.append((f"stripes_shape_{k}", f"(l : Lanes) ({' '.join(names)} : Byte)",
                     "stripes l [" + ", ".join(names) + "]", f"({lanes}, [{', '.join(rest)}])"))
    return rows


def declarations():
    """Every registered proposition with its module, in the order the modules state them."""
    out = [{"name": "StripeStream." + n, "module": "StripeStream", "type": t} for n, t in MODEL]
    for name, binders, statement, _ in RULES:
        out.append({"name": "StripeWords." + name, "module": "StripeWords",
                    "type": (f"∀ {binders}, " if binders else "") + statement})
    for name, binders, left, right in shapes():
        out.append({"name": "StripeWords." + name, "module": "StripeWords", "type": f"∀ {binders}, {left} = {right}"})
    for name, read, start in READS:
        out.append({"name": "StripeWords." + name, "module": "StripeWords",
                    "type": f"∀ (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (tail : List Byte), "
                            f"{read} ⟨seed, ⟨l, f, tail⟩, total⟩ = "
                            f"avalanche (consume (({start}) + BitVec.ofNat 32 total) tail)"})
    return out


def module():
    out = ["import StripeStream", "open StripeStream", "namespace StripeWords", "",
           "/-! The rewrites the checker applies while it builds a term. -/"]
    for name, binders, statement, proof in RULES:
        out.append(f"theorem {name}{' ' + binders if binders else ''} : {statement} := by\n  {proof}")
    out += ["", "/-! The word forms of the released instructions are the model's functions. -/"]
    for name, binders, left, right in shapes():
        proof = "by\n  simp [stripes]" if name.startswith("stripes_shape") else "rfl"
        out.append(f"theorem {name} {binders} :\n    {left} = {right} := {proof}")
    out += ["", "/-! What each read of the model computes on an explicit state. -/"]
    for name, read, start in READS:
        out.append(f"theorem {name} (seed : Word) (l : Lanes) (f : Bool) (total : Nat) (tail : List Byte) :\n"
                   f"    {read} ⟨seed, ⟨l, f, tail⟩, total⟩ = "
                   f"avalanche (consume (({start}) + BitVec.ofNat 32 total) tail) := rfl")
    out += ["", "end StripeWords"]
    return "\n".join(out) + "\n"


def recipe():
    """The registration of both modules. `lib/benchmark/stripe-stream` holds what this prints."""
    import hashlib
    from pathlib import Path
    here = Path(__file__).resolve().parent
    root = here.parents[2]
    sha = lambda data: hashlib.sha256(data).hexdigest()
    pinned = ["stripe_lean.py", "stripe_relation.py", "stream_machine.py"]
    model = "lib/benchmark/stripe-stream/StripeStream.lean"
    return {
        "schema": "lean-kernel-recipe/v1", "tool": "tool:lean-4.36.0", "policy": "foundational-v1",
        "id": "xxh32-stripe-stream/v1", "algorithm": "xxh32",
        "property": "Stripe-boundary equivalence of the XXH32 stream: every partition, reset, the three "
                    "finalizer tests and the word forms of the released instructions",
        "parameters": {"wordBits": 32, "byteBits": 8, "stripeBytes": 16},
        "application": "stripe-stream-transitions/v1",
        "prerequisites": [
            "the transition receipt of each release: every update, read, reset and constructor shape of the receiver",
            "the selector cover of the registered caller on the same class files",
        ],
        "modules": [
            {"name": "StripeStream", "source": model, "sha256": sha((root / model).read_bytes()), "imports": [],
             "open": ["StripeStream"]},
            {"name": "StripeWords", "imports": ["StripeStream"], "open": ["StripeStream", "StripeWords"],
             "sha256": sha(module().encode()),
             "generator": {"program": str((here / "stripe_lean.py").relative_to(root)), "arguments": [],
                           "template": "stripe-words/checker-forms",
                           "inputs": {str((here / n).relative_to(root)): sha((here / n).read_bytes()) for n in pinned}}},
        ],
        "declarations": declarations(),
        "control": {"module": "StripeStream",
                    "proposition": "StripeStream.lengthValue (StripeStream.update (StripeStream.start 0) "
                                   "(StripeStream.payload 16)) = 0xf4379fd5"},
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["--recipe"]:
        print(json.dumps(recipe(), indent=2, ensure_ascii=False))
    else:
        print(module(), end="")
