"""Emit the released MurmurHash3 transition bridge discharging word facts via shared WordLemmas."""
from codec_transition import blocks, finish, key, rot, word


class LeanWords:
    operators = {
        "bvadd": "+",
        "bvsub": "-",
        "bvmul": "*",
        "bvor": "|||",
        "bvxor": "^^^",
        "bvand": "&&&",
        "bvshl": "<<<",
        "bvlshr": ">>>",
    }

    def op(self, op, a, b):
        def term(x):
            return f"(0x{x & 0xffffffff:08x} : BitVec 32)" if type(x) is int else x

        if a == 0 and op in ("bvadd", "bvor", "bvxor"):
            return b
        if b == 0 and op in ("bvadd", "bvsub", "bvor", "bvxor", "bvshl", "bvlshr"):
            return a
        if op in ("bvshl", "bvlshr"):
            if type(b) != int:
                raise ValueError("symbolic shift in Lean reference template")
            return f"({term(a)} {self.operators[op]} {b % 32})"
        return f"({term(a)} {self.operators[op]} {term(b)})"


def statements():
    m = LeanWords()
    out = ["import StreamHash", "import WordLemmas", "open StreamHash", "namespace ReleasedStream"]
    for n in (13, 15):
        out.append(f"theorem rot{n} (h : Word) : {rot(m, 'h', n)} = h.rotateLeft {n} := WordLemmas.rotl{n} h")
    names = ["a", "b", "c", "d"]
    signed = [f"({x}.signExtend 32)" for x in names]
    for n in range(1, 5):
        params = " ".join(names[:n])
        packed = " ++ ".join(names[:n][::-1])
        rhs = f"({packed}).zeroExtend 32" if n != 4 else f"({packed})"
        out.append(
            f"theorem pack{n} ({params} : Byte) : {word(m, signed[:n])} = {rhs} := WordLemmas.pack{n} {params}"
        )
    out.append(f"theorem keyed (h : Word) : {key(m, 'h')} = key h := by simp only [key, rot15]")
    h, _ = blocks(m, "h", signed)
    out.append(
        f"theorem mixed (h : Word) (a b c d : Byte) : {h} = block h a b c d := by\n"
        "  unfold block\n"
        "  rw [pack4, keyed, rot13]"
    )
    for n in range(4):
        params = " (" + " ".join(names[:n]) + " : Byte)" if n else ""
        tail = [".zero", ".one a", ".two a b", ".three a b c"][n]
        expression = finish(m, "h", signed[:n], "count")
        proof = (
            f"simp only [finish, finalMix, pack{n}, keyed]"
            if n
            else "simp only [finish, finalMix, ← WordLemmas.xor_zero_left_assoc]"
        )
        out.append(
            f"theorem end{n} (h count : Word){params} : {expression} = finish ⟨h, {tail}⟩ count := by\n  {proof}"
        )
    out += [
        "#check arbitrary_stream",
        "#check reset_stream",
        "#print axioms mixed",
        "#print axioms end3",
        "end ReleasedStream",
    ]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(statements(), end="")
