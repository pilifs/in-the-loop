"""Checks of the stream checker's own layers, with no release and no JVM.

The selector bits against every assignment, each word rewrite against arithmetic on random values, the
model forms against a reference written here from the specification, the leaf tiling, and the
registration against its generator. The releases themselves are read by the registered jobs.
"""
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.append(str(ROOT / "examples/tools"))
sys.path.append(str(ROOT / "lib/tools"))

import history_cover
import stripe_lean
from cost_tier import cost
from stream_machine import M32, M64, Bits, Deployment, Machine, Refuse, Sym, Thrown, Words, bits_op, s32
from stripe_relation import Shapes
from targets import runtime_jdk
sys.path.append(str(Path(__file__).resolve().parents[3] / "lib/tools"))
from cost_tier import cost  # noqa: E402

PRIMES = (0x9e3779b1, 0x85ebca77, 0xc2b2ae3d, 0x27d4eb2f, 0x165667b1)


def reference(data, seed):
    """XXH32 as the specification writes it, on Python integers."""
    p1, p2, p3, p4, p5 = PRIMES
    rotl = lambda x, r: ((x << r) | (x >> (32 - r))) & M32
    word = lambda i: int.from_bytes(data[i:i + 4], "little")
    at, n = 0, len(data)
    if n >= 16:
        lanes = [(seed + p1 + p2) & M32, (seed + p2) & M32, seed & M32, (seed - p1) & M32]
        while n - at >= 16:
            lanes = [(rotl((lane + word(at + 4 * i) * p2) & M32, 13) * p1) & M32 for i, lane in enumerate(lanes)]
            at += 16
        h = sum(rotl(lane, r) for lane, r in zip(lanes, (1, 7, 12, 18))) & M32
    else:
        h = (seed + p5) & M32
    h = (h + n) & M32
    while n - at >= 4:
        h = (rotl((h + word(at) * p3) & M32, 17) * p4) & M32
        at += 4
    for b in data[at:]:
        h = (rotl((h + b * p5) & M32, 11) * p1) & M32
    h = ((h ^ (h >> 15)) * p2) & M32
    h = ((h ^ (h >> 13)) * p3) & M32
    return h ^ (h >> 16)


def payload(n):
    return bytes((0x80 + 73 * i) & 0xff for i in range(n))


def value(term, env, bits):
    """The unsigned value of a term, or of a constant at `bits`, under an assignment of its variables."""
    if not isinstance(term, Sym):
        return term & ((1 << bits) - 1)
    mask = (1 << term.bits) - 1
    if term.op == "var":
        return env[term.args[0]] & mask
    if term.op in ("sext", "zext", "low"):
        inner = term.args[0]
        v = value(inner, env, inner.bits)
        if term.op == "sext" and v >> (inner.bits - 1):
            v -= 1 << inner.bits
        return v & mask
    a = value(term.args[0], env, term.bits)
    if term.op in ("bvshl", "bvlshr"):
        return (a << term.args[1] if term.op == "bvshl" else a >> term.args[1]) & mask
    b = value(term.args[1], env, term.bits)
    return {"bvadd": a + b, "bvsub": a - b, "bvmul": a * b, "bvand": a & b, "bvor": a | b, "bvxor": a ^ b}[term.op] & mask


def sext(v, bits):
    return v - (1 << bits) if v >> (bits - 1) else v


def assigned(word, env):
    """A selector word under an assignment of its free bits, as a signed int."""
    if type(word) is int:
        return word
    return s32(sum(((t if t < 2 else env[(t >> 1) - 1] ^ (t & 1)) << i) for i, t in enumerate(word.a)))


class SelectorBits(unittest.TestCase):
    PATTERN = [0, ("v", 0), 1, 0, ("v", 1), 0, 0, 1, ("v", 2)] + [0] * 23

    def test_an_operation_with_a_constant_holds_under_every_assignment(self):
        word = Bits.free(self.PATTERN)
        java = {"iadd": lambda a, b: s32(a + b), "isub": lambda a, b: s32(a - b), "iand": lambda a, b: a & b,
                "ior": lambda a, b: a | b, "ixor": lambda a, b: a ^ b, "ishl": lambda a, b: s32(a << (b & 31)),
                "ishr": lambda a, b: a >> (b & 31), "iushr": lambda a, b: s32((a & M32) >> (b & 31)),
                "idiv": lambda a, b: a // b, "irem": lambda a, b: a % b}
        answered = 0
        for op, constant in itertools.product(java, (0, 1, 2, 4, 8, 16, 0x24, 0x100, 0x7fffffff, -1, -256)):
            for left, right in ((word, constant), (constant, word)):
                try:
                    found = bits_op(op, left, right)
                except Refuse:
                    continue
                answered += 1
                for bits in itertools.product((0, 1), repeat=3):
                    a, b = assigned(left, bits), assigned(right, bits)
                    self.assertEqual(assigned(found, bits), java[op](a, b), (op, left, right, bits))
        self.assertGreater(answered, 80)

    def test_two_free_bits_in_one_bit_are_refused(self):
        one = Bits.free([("v", 0)] + [0] * 31)
        other = Bits.free([("v", 1)] + [0] * 31)
        for op in ("iand", "ior", "ixor", "iadd"):
            with self.assertRaisesRegex(Refuse, "two free selector bits"):
                bits_op(op, one, other)
        self.assertEqual(bits_op("ixor", one, one), 0)
        self.assertEqual(bits_op("ior", one, bits_op("ixor", one, 1)), 1)

    def test_the_bounds_of_a_word_are_its_least_and_greatest_assignment(self):
        word = Bits.free(self.PATTERN)
        every = [assigned(word, bits) for bits in itertools.product((0, 1), repeat=3)]
        self.assertEqual(word.bounds(), (min(every), max(every)))
        with self.assertRaisesRegex(Refuse, "sign of a selector word"):
            Bits.free([0] * 31 + [("v", 0)]).bounds()

    def test_a_distance_or_divisor_that_is_not_fixed_is_refused(self):
        word = Bits.free(self.PATTERN)
        for op, right in (("ishl", word), ("idiv", 3), ("irem", 0), ("idiv", -2), ("imul", 2)):
            with self.assertRaises(Refuse):
                bits_op(op, word, right)


class WordRewrites(unittest.TestCase):
    def cases(self, w):
        b, h = w.var("b", 8), w.var("h", 32)
        x, y, t = w.var("x", 64), w.var("y", 64), w.var("t", 64)
        return {
            "byte_mask": (lambda: w.op("bvand", 32, w.ext("sext", b, 32), 0xff), lambda e: e["b"]),
            "byte_store": (lambda: w.low(w.ext("sext", b, 32), 8), lambda e: e["b"]),
            "unsigned_widening": (lambda: w.op("bvand", 64, w.ext("sext", h, 64), M32), lambda e: e["h"]),
            "long_count": (lambda: w.low(w.op("bvadd", 64, w.ext("sext", h, 64), t), 32),
                           lambda e: (sext(e["h"], 32) + e["t"]) & M32),
            "long_byte_mask": (lambda: w.op("bvand", 64, w.ext("sext", b, 64), 0xff), lambda e: e["b"]),
            "low_mask": (lambda: w.low(w.op("bvand", 64, x, M32), 32), lambda e: e["x"] & M32),
            "low_or": (lambda: w.low(w.op("bvor", 64, x, y), 32), lambda e: (e["x"] | e["y"]) & M32),
            "low_shift": (lambda: w.low(w.op("bvshl", 64, x, 24), 32), lambda e: (e["x"] << 24) & M32),
            "low_zext": (lambda: w.low(w.ext("zext", b, 64), 32), lambda e: e["b"]),
            "sign_twice": (lambda: w.ext("sext", w.ext("sext", b, 32), 64), lambda e: sext(e["b"], 8) & M64),
        }

    def test_each_rewrite_keeps_the_value_of_the_word_it_replaces(self):
        w = Words()
        cases = self.cases(w)
        self.assertEqual(set(cases), set(Words.RULES))
        rng = random.Random(20261214)
        edges = (0, 1, 0x7f, 0x80, 0xff, 0x7fffffff, 0x80000000, M32, 1 << 32, M64)
        for name, (build, meaning) in cases.items():
            before = w.applied[name]
            term = build()
            self.assertGreater(w.applied[name], before, name)
            for round_ in range(300):
                pick = (lambda bits: rng.choice(edges) if round_ % 3 == 0 else rng.getrandbits(bits))
                env = {"b": pick(8) & 0xff, "h": pick(32) & M32, "x": pick(64) & M64, "y": pick(64) & M64,
                       "t": pick(64) & M64}
                bits = term.bits if isinstance(term, Sym) else 32
                self.assertEqual(value(term, env, bits), meaning(env) & ((1 << bits) - 1), (name, env))

    def test_every_rewrite_and_unit_law_is_a_statement_of_the_bridge(self):
        stated = {name for name, *_ in stripe_lean.RULES}
        self.assertLessEqual(set(Words.RULES), stated)
        self.assertLessEqual({"unit_laws_32", "unit_laws_64"}, stated)

    def test_a_zero_leaves_the_other_operand_as_the_unit_laws_say(self):
        w = Words()
        for bits in (32, 64):
            x = w.var(f"x{bits}", bits)
            for op in ("bvadd", "bvsub", "bvor", "bvxor", "bvshl", "bvlshr", "bvashr"):
                self.assertIs(w.op(op, bits, x, 0), x)
            for op in ("bvadd", "bvor", "bvxor"):
                self.assertIs(w.op(op, bits, 0, x), x)
            # No law is applied where none holds: these stay terms.
            for op, a, c in (("bvsub", 0, x), ("bvand", x, 0), ("bvmul", x, 0), ("bvmul", x, 1)):
                self.assertIsInstance(w.op(op, bits, a, c), Sym)

    def test_equal_words_are_one_term_and_different_words_are_not(self):
        w = Words()
        s = Shapes(w)
        a, c = w.var("a"), w.var("c")
        self.assertIs(s.round(a, c), s.round(a, c))
        self.assertIsNot(s.round(a, c), s.round(c, a))
        self.assertIsNot(w.op("bvadd", 32, a, c), w.op("bvadd", 32, c, a))
        self.assertIsNot(s.rotl(a, 13), s.rotl(a, 12))

    def test_constants_fold_at_the_width_of_the_operation(self):
        w = Words()
        self.assertEqual(w.op("bvadd", 32, 0x7fffffff, 1), -0x80000000)
        self.assertEqual(w.op("bvmul", 32, PRIMES[0], PRIMES[1]), s32(PRIMES[0] * PRIMES[1]))
        self.assertEqual(w.op("bvshl", 32, 1, 33), 2)
        self.assertEqual(w.op("bvashr", 32, -8, 1), -4)
        self.assertEqual(w.op("bvlshr", 32, -8, 1), 0x7ffffffc)
        self.assertEqual(w.op("bvadd", 64, M64, 1), 0)
        with self.assertRaisesRegex(Refuse, "symbolic shift distance"):
            w.op("bvshl", 32, 1, w.var("k"))


class ModelForms(unittest.TestCase):
    def test_the_forms_compute_the_reference_on_every_length_through_two_stripes(self):
        s = Shapes(Words())
        rng = random.Random(16)
        for n in range(50):
            for seed in (0, 1, M32, rng.getrandbits(32)):
                data = bytes(rng.getrandbits(8) for _ in range(n))
                self.assertEqual(s.one_shot(list(data), s32(seed)) & M32, reference(data, seed), (n, seed))

    def test_the_vectors_the_kernel_checks_are_the_reference_values(self):
        s = Shapes(Words())
        vectors = {0: 0x02cc5d05, 15: 0xd42dac75, 16: 0xf4379fd5, 17: 0x7b6fd715}
        for n, expected in vectors.items():
            data = b"" if n == 0 else payload(n)
            self.assertEqual(reference(data, 0), expected)
            self.assertEqual(s.one_shot(list(data), 0) & M32, expected)
        stated = " ".join(t for _, t in stripe_lean.MODEL)
        for expected in vectors.values():
            self.assertIn(f"0x{expected:08x}", stated)

    def test_the_signed_length_read_at_sixteen_bytes_is_the_value_the_bridge_names(self):
        # Codec 1.13 folds the stripe and then starts from the third lane plus the fifth prime.
        s = Shapes(Words())
        lanes, tail = s.stripes(s.seeded(0), list(payload(16)))
        self.assertEqual(tail, [])
        observed = s.finish(s.o("add", lanes[2], s32(PRIMES[4])), 16, tail) & M32
        self.assertEqual(observed, 0x7e130e81)
        self.assertNotEqual(observed, reference(payload(16), 0))
        self.assertIn("0x7e130e81", dict(stripe_lean.MODEL)["boundary_vector"])

    def test_a_symbolic_form_takes_the_reference_value_under_any_assignment(self):
        w = Words()
        s = Shapes(w)
        rng = random.Random(33)
        for n in (0, 3, 4, 15, 16, 17, 33):
            xs = [w.var(f"x{i}", 8) for i in range(n)]
            term = s.one_shot(xs, w.var("seed"))
            for _ in range(5):
                data = bytes(rng.getrandbits(8) for _ in range(n))
                seed = rng.getrandbits(32)
                env = {"seed": seed, **{f"x{i}": v for i, v in enumerate(data)}}
                self.assertEqual(value(term, env, 32), reference(data, seed), (n, seed))

    def test_the_registered_recipe_is_what_the_generator_writes(self):
        recipe = stripe_lean.recipe()
        path = ROOT / "lib/benchmark/stripe-stream/xxh32-stripe-stream.lean-recipe.json"
        self.assertEqual(json.loads(path.read_bytes()), recipe,
                         "regenerate it: python3 verification/experiments/proof-follow-ups/stripe_lean.py --recipe")
        names = [d["name"] for d in recipe["declarations"]]
        self.assertEqual(len(names), len(set(names)))
        modules = [d["module"] for d in recipe["declarations"]]
        self.assertEqual(modules, sorted(modules, key=["StripeStream", "StripeWords"].index))
        # The control is the released 1.13 read stated as if it were the one-shot value: false, and near.
        self.assertIn("lengthValue", recipe["control"]["proposition"])
        self.assertIn("0xf4379fd5", recipe["control"]["proposition"])

    def test_the_module_states_one_form_for_each_tail_length_and_stripe_count(self):
        text = stripe_lean.module()
        for k in range(16):
            self.assertIn(f"theorem consume_shape_{k} ", text)
        for k in (16, 17, 32, 33):
            self.assertIn(f"theorem stripes_shape_{k} ", text)
        self.assertNotIn("sorry", text)
        self.assertNotIn("native_decide", text)
        self.assertNotIn("bv_decide", text)


class LeafTiling(unittest.TestCase):
    def test_the_leaves_tile_the_guard_once(self):
        rows = history_cover.leaves()
        self.assertEqual(len(rows), 36)
        self.assertEqual(history_cover.check_tiling(rows), history_cover.SELECTORS)
        self.assertEqual(sum(1 << r["free"] for r in rows if r["length"] == 16), 65536)

    def test_a_gap_an_overlap_or_a_block_off_its_alignment_is_refused(self):
        rows = history_cover.leaves()
        for changed in (rows[:-1], rows + [rows[3]], [dict(rows[0], low=1)] + rows[1:],
                        [dict(r, free=r["free"] + (r is rows[5])) for r in rows]):
            with self.assertRaisesRegex(Refuse, "selector cover"):
                history_cover.check_tiling(changed)

    def test_a_leaf_selector_holds_exactly_the_codes_of_its_block(self):
        for row in history_cover.leaves():
            word = history_cover.selector(row)
            if not row["free"]:
                self.assertEqual(word, row["low"])
                continue
            self.assertEqual(word.bounds(), (row["low"], row["low"] + (1 << row["free"]) - 1))
            self.assertEqual(len({t for t in word.a if t > 1}), row["free"])

    def test_a_leaf_is_the_seed_and_length_the_caller_decodes(self):
        # The caller's own decoding, on the first and last code of each block.
        for row in history_cover.leaves():
            for code in (row["low"], row["low"] + (1 << row["free"]) - 1):
                seed, local = -(code // 131072), code % 131072
                self.assertEqual((seed, local.bit_length()), (row["seed"], row["length"]))


# Loops, arrays, int and long arithmetic, an object with a buffer, a static initialiser, a copy, a clone,
# a comparison of arrays and an exception caught by the caller: what the released stream classes use.
PROBE = """\
public final class Probe {
    static final int[] TABLE = new int[8];
    static int count;
    static { for (int i = 0; i < 8; i++) TABLE[i] = i * 0x9e3779b1; }
    private final byte[] buffer = new byte[16];
    private int pos;
    private long total;

    static int rotl(int x, int r) { return (x << r) | (x >>> (32 - r)); }

    static int words(int seed, int n) {
        byte[] a = new byte[n];
        for (int i = 0; i < n; i++) a[i] = (byte) (seed + 73 * i);
        int h = seed;
        for (int i = 0; i + 4 <= n; i += 4)
            h = rotl(h + ((a[i] & 0xff) | ((a[i + 1] & 0xff) << 8) | ((a[i + 2] & 0xff) << 16)
                    | ((a[i + 3] & 0xff) << 24)) * 0x85ebca77, 13) * 0x9e3779b1;
        return h ^ (h >>> 15);
    }

    static int longs(int x, int n) {
        long t = x & 0xffffffffL;
        for (int i = 0; i < n; i++) t = t * 31 + (t >>> 7) - (t << 3);
        if (t >= 16) t ^= 0x55;
        return (int) (t ^ (t >>> 32));
    }

    void put(byte[] src, int off, int len) {
        if (pos + len > 16) {
            int size = 16 - pos;
            System.arraycopy(src, off, buffer, pos, size);
            fold();
            off += size;
            len -= size;
        }
        System.arraycopy(src, off, buffer, pos, len);
        pos += len;
        total += len;
    }

    void fold() {
        for (int i = 0; i < 16; i++) count += buffer[i] * (i + 1);
        pos = 0;
    }

    static int object(int seed, int cut) {
        if (cut < 0 || cut > 20) throw new IllegalArgumentException("cut");
        byte[] a = new byte[20];
        for (int i = 0; i < 20; i++) a[i] = (byte) (seed * (i + 3));
        count = 0;
        Probe p = new Probe();
        p.put(a, 0, cut);
        p.put(a, cut, 20 - cut);
        byte[] copy = a.clone();
        return count * 31 + p.pos + (int) p.total + (java.util.Arrays.equals(copy, a) ? 1 : 0) + TABLE[seed & 7];
    }

    static int caught(int x, int y) {
        try {
            return object(x, y);
        } catch (IllegalArgumentException e) {
            return -7;
        }
    }

    static int divide(int a, int b) { return a / 8 + a % 8 + (a >> (b & 31)) + (a >>> (b & 31)); }

    public static void main(String[] args) {
        int[] xs = {0, 1, 2, 7, 16, 17, 33, -1, -8, 0x7fffffff, 0x80000000, 0x12345678};
        int[] ns = {0, 1, 3, 4, 5, 15, 16, 17, 20, 21, -1};
        for (int x : xs) for (int n : ns) {
            if (n >= 0 && n <= 40) System.out.println("words " + x + " " + n + " " + words(x, n));
            if (n >= 0) System.out.println("longs " + x + " " + n + " " + longs(x, n));
            String r;
            try { r = "" + object(x, n); } catch (IllegalArgumentException e) { r = "throws java/lang/IllegalArgumentException"; }
            System.out.println("object " + x + " " + n + " " + r);
            System.out.println("caught " + x + " " + n + " " + caught(x, n));
            System.out.println("divide " + x + " " + n + " " + divide(x, n));
        }
    }
}
"""


class ExecutorAgainstTheJvm(unittest.TestCase):
    @cost("tool")
    def test_the_executor_returns_what_the_jvm_returns_on_one_compiled_class(self):
        home = runtime_jdk.home("21")
        if not home or not (Path(home) / "jmods/java.base.jmod").is_file():
            self.skipTest("no JDK 21 with its module files here")
        with tempfile.TemporaryDirectory(prefix="stripe-probe-") as temp:
            source, classes = Path(temp) / "Probe.java", Path(temp) / "classes"
            source.write_text(PROBE)
            subprocess.run([f"{home}/bin/javac", "-J-XX:-UsePerfData", "--release", "21", "-proc:none", "-d",
                            str(classes), str(source)], check=True, timeout=60)
            lines = subprocess.run([f"{home}/bin/java", "-XX:-UsePerfData", "-Xmx128m", "-cp", str(classes), "Probe"],
                                   check=True, timeout=60, stdout=subprocess.PIPE, text=True).stdout.splitlines()
            self.assertEqual(len(lines), 636)
            deployment = Deployment([classes], home)
            thrown = 0
            for line in lines:
                name, x, y, *expected = line.split()
                try:
                    found = str(Machine(deployment).call("Probe", name, "(II)I", [int(x), int(y)]))
                except Thrown as stop:
                    found, thrown = "throws " + stop.cls, thrown + 1
                self.assertEqual(found, " ".join(expected), line)
            self.assertGreater(thrown, 0)


if __name__ == "__main__":
    unittest.main()
