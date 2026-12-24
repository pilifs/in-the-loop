#!/usr/bin/env python3
"""Compare the tool's own checker with a JVM on random arithmetic.

    python3 lib/tools/random_arithmetic.py --checker lib/target/release/jvmcontract --profile ends --seeds 1-4

A random method takes two integers through divisions, remainders, sums, choices and loops of remainders. A JVM tries
every pair of values that its guard allows, so all that it can return is known. The checker is then asked up to four
claims. Two are true: no pair gives a certain value next to one that some pair gives, and every result lies between the
least and the greatest. Two are false: the method never returns its rarest value, and it stays below its greatest.
A wrong answer is a defect in the checker, and the command exits with one. An open answer is counted and is no defect.

The profiles choose what the methods look like:

    plain       up to 400,000 values of one number and up to 40 of the other
    wide        up to three million values, with the divisors that calendars use
    calendar    the first lines take a number apart as a calendar does, some with a constant that is wrong
    ends        both numbers near an end of the int or long range, where arithmetic wraps
    edges       numbers near zero beside constants near an end of the range
    identities  whether two ways to compute one thing agree, many of which differ on a few numbers
    library     half of it the JDK's integer methods, overflow checks, tables, bytes read as words, boxes and digits
    arrays      small arrays of integers and booleans, written, copied, filled, swapped and shared at computed places
    floats      half of it conversions, comparisons and arithmetic of floats and doubles, near the values where they change

A seed gives the same methods every time. summary.json in --out has the counts, the reasons that claims stay open for,
the checker's digest and the source of every method that was answered wrongly.
"""
import argparse
import collections
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

PROFILES = ("plain", "wide", "calendar", "ends", "edges", "identities", "library", "arrays", "floats")
SMALL = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 16, 20, 24, 25, 30, 31, 32, 60, 64, 100, 127, 128]
LARGE = [255, 256, 365, 366, 400, 719, 1000, 1024, 1440, 1461, 3600, 4096, 7200, 10000, 36524, 36525, 65535, 65536,
         86400, 100000, 146097, 604800, 1000000]
HUGE = [2**30, 2**31 - 1, 10**9, 86400000, 715827883, 1431655765, 306783379]
CALENDAR = [1461, 36524, 36525, 146097, 86400, 604800, 400, 100, 365, 366, 1440, 1000, 153, 5000, 7, 12, 30, 60, 24, 4]
RULES = ("quotients", "common_divisors", "cycles", "reciprocals_proved", "read_backs_proved", "inputs_tried", "calls_drawn")
END = {"int": 2**31, "long": 2**63}
# Encodings about which floats and doubles change: zero, the least normal one, one, where the last bit counts one, two to
# the 31 and 63, infinity and a NaN. Each has a negative twin.
FLOATS = {"int": [0, 0x00800000, 0x3f800000, 0x4b000000, 0x4f000000, 0x5f000000, 0x7f800000, 0x7fc00000],
          "long": [0, 1 << 52, 0x3ff << 52, 0x433 << 52, 0x41e << 52, 0x43e << 52, 0x7ff << 52, 0x7ff8 << 48]}
CELLS = ("int", "long", "byte", "short", "char", "boolean")
LEFT_OUT = "throws"
DECIDED = ("verified", "violation")

HELPERS = """public class Arithmetic {
    static long common(long n, long d) {
        long a = Math.abs(n), b = d;
        while (b != 0) { long left = a % b; a = b; b = left; }
        return a;
    }
    static int common(int n, int d) {
        int a = n, b = d;
        while (b != 0) { int last = b; b = a % b; a = last; }
        return a;
    }
    static long few(long x, long y, long m) { long d = y % m; return d == 0 ? x : x / d * d + d; }
    static int few(int x, int y, int m) { int d = y % m; return d == 0 ? x : x % d - x / d * d; }

"""
LIBRARY = """    static int times(int x, int y) {
        try { return Math.multiplyExact(x, y); } catch (ArithmeticException e) { return -7; }
    }
    static long times(long x, long y) {
        try { return Math.multiplyExact(x, y); } catch (ArithmeticException e) { return -7; }
    }
    static int plus(int x, int y) {
        try { return Math.addExact(x, Math.negateExact(y)); } catch (ArithmeticException e) { return 5; }
    }
    static long plus(long x, long y) {
        try { return Math.toIntExact(Math.subtractExact(x, y)); } catch (ArithmeticException e) { return 5; }
    }
    static int safe(int x, int y) { int z = x * y; return x != 0 && z / x != y ? -3 : z; }
    static long safe(long x, long y) { long z = x * y; return x != 0 && z / x != y ? -3 : z; }
    static int digits(int x) { int sum = 0; while (x != 0) { sum += x % 10; x /= 10; } return sum; }
    static long digits(long x) { long sum = 0; while (x != 0) { sum += x % 10; x /= 10; } return sum; }
    static int turned(int x) { int y = 0; while (x != 0) { y = y * 10 + x % 10; x /= 10; } return y; }
    static long turned(long x) { long y = 0; while (x != 0) { y = y * 10 + x % 10; x /= 10; } return y; }
    static int bytes(int x) {
        byte[] b = {(byte) x, (byte) (x >> 8), (byte) (x >> 16), (byte) (x >> 24)};
        return b[0] << 24 | (b[1] & 255) << 16 | (b[2] & 255) << 8 | b[3] & 255;
    }
    static long bytes(long x) {
        byte[] b = new byte[8];
        for (int i = 0; i < 8; i++) b[i] = (byte) (x >>> 8 * i);
        long y = 0;
        for (int i = 7; i >= 0; i--) y = y << 8 | b[i] & 255;
        return y;
    }
    static int buffer(int x) { return ByteBuffer.wrap(new byte[4]).order(ByteOrder.LITTLE_ENDIAN).putInt(0, x).order(ByteOrder.BIG_ENDIAN).getInt(0); }
    static long buffer(long x) { return ByteBuffer.wrap(new byte[8]).putLong(0, x).getInt(4); }
    static int boxes(int x, int y) { Integer p = x % 100, q = y % 100; return p == q ? 1 : p.equals(y) ? 2 : p.hashCode() - q; }
    static long boxes(long x, long y) { Long p = x % 100, q = y % 100; return p == q ? 1 : p.equals(y) ? 2 : p.hashCode() - q; }

"""
ARRAYS = """    static long sum(int[] v) { long s = 0; for (int x : v) s = 3 * s + x; return s; }
    static long sum(long[] v) { long s = 0; for (long x : v) s = 3 * s + x; return s; }
    static long sum(byte[] v) { long s = 0; for (byte x : v) s = 3 * s + x; return s; }
    static long sum(short[] v) { long s = 0; for (short x : v) s = 3 * s + x; return s; }
    static long sum(char[] v) { long s = 0; for (char x : v) s = 3 * s + x; return s; }
    static long sum(boolean[] v) { long s = 0; for (boolean x : v) s = 3 * s + (x ? 1 : 0); return s; }

"""
TABLES = """class Tables {
    static final int[] SQUARES = {0, 1, 4, 9, 16, 25, 36, 49, 64, 81, 100, 121, 144, 169, 196, 225};
    static final int[] SAME = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15};
    static final byte[] DAYS = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
}
"""
TRIED = """import java.util.*;
import java.util.concurrent.*;

public class Tried {
    interface Method { long at(long a, long b); }
    static final String[] SAID = new String[%d];

    static void tried(int i, long a0, long a1, long b0, long b1, Method method) {
        long[] all = new long[Math.toIntExact((a1 - a0 + 1) * (b1 - b0 + 1))];
        int n = 0;
        try {
            for (long b = b0; ; b++) {
                for (long a = a0; ; a++) {
                    all[n++] = method.at(a, b);
                    if (a == a1) break;
                }
                if (b == b1) break;
            }
        } catch (ArithmeticException e) {
            SAID[i] = "throws";
            return;
        }
        Arrays.sort(all);
        long rare = 0;
        int times = Integer.MAX_VALUE, at = 0;
        for (int from = 0, to; from < n; from = to) {
            for (to = from; to < n && all[to] == all[from]; to++) { }
            long mixed = all[from] * 0x9E3779B97F4A7C15L;
            if (to - from < times || to - from == times && Long.compareUnsigned(mixed, rare * 0x9E3779B97F4A7C15L) < 0) {
                times = to - from; rare = all[from]; at = from;
            }
        }
        while (at + 1 < n && all[at + 1] - all[at] <= 1 && all[at + 1] >= all[at]) at++;
        SAID[i] = rare + " " + times + " " + (all[at] + 1) + " " + all[0] + " " + all[n - 1];
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(Integer.parseInt(args[0]));
        List<Future<?>> all = new ArrayList<>();
%s        for (Future<?> one : all) one.get();
        pool.shutdown();
        for (String line : SAID) System.out.println(line);
    }
}
"""


def literal(n, kind):
    """A constant, wrapped where it is too large for its type."""
    n = (n + END[kind]) % (2 * END[kind]) - END[kind]
    text = f"{n}L" if kind == "long" else str(n)
    return f"({text})" if n < 0 else text


class Method:
    """One random method of `a` and `b`, with the range of each."""

    def __init__(self, number, profile, r):
        self.number, self.profile, self.r = number, profile, r
        self.kinds = [r.choice(["int", "int", "long"]) for _ in "ab"]
        self.ranges = [self.range(n, kind) for n, kind in zip(self.sizes(), self.kinds)]
        self.names = list(zip("ab", self.kinds))
        self.lines = []
        if profile == "calendar":
            self.take_apart()
        if profile == "arrays":
            self.over_arrays()
        few = {"calendar": (1, 3), "identities": (0, 2), "ends": (1, 4), "arrays": (0, 2), "floats": (1, 4)}.get(profile, (2, 7))
        for i in range(r.randint(*few)):
            self.assign(f"v{i}")
        self.kind = r.choice(["int", "long"])
        self.result = self.identity() if profile == "identities" else self.last()

    # The inputs

    def sizes(self):
        r = self.r
        if self.profile in ("wide", "calendar"):
            return r.choice([300_000, 700_000, 1_500_000, 3_000_000]), r.choice([1, 2, 3])
        few = r.choice([1, 2, 7, 13, 16, 40])
        if self.profile == "floats":
            # Most arithmetic is decided for up to 64 pairs of operands.
            return r.choice([(16, 4), (64, 1), (30, 2), (1000, 1), (2000, 2), (6000, 1)])
        return (6_000 if self.profile == "ends" else r.choice([5_000, 20_000, 60_000, 150_000, 400_000]) // max(1, few // 4)), few

    def range(self, n, kind):
        r, end = self.r, END[kind]
        if self.profile == "floats" and r.random() < .75:
            near = r.choice(FLOATS[kind]) - r.choice([0, 0, end])
            low = min(max(near - r.choice([0, 1, n // 2, n - 1]), -end), end - n)
        elif self.profile == "ends":
            near = r.choice([0, 0, 1, 5, 400, 1000, 70_000])
            middle = 2**31 if kind == "long" else end // 2
            low = r.choice([end - n - near, end - n - near, near - end, near - end, -(n // 2), middle - n // 2, -middle - n // 2])
        else:
            low = r.choices([0, -(n // 2), r.randrange(-3 * n, 3 * n), end - n, -end], [30, 45, 15, 5, 5])[0]
        return low, low + n - 1

    # The arithmetic

    def constant(self, kind, small=False):
        r = self.r
        if self.profile in ("wide", "calendar") and r.random() < .55:
            return r.choice([1, 1, -1]) * r.choice(CALENDAR)
        if self.profile == "edges" and r.random() < .35:
            return r.choice([-1, 1]) * (r.choice([END[kind], END[kind], END[kind] // 2, 2**31]) - r.choice([0, 1, 2, 7, 400, 70_000]))
        n = r.choice(r.choices([SMALL, LARGE, HUGE], [60, 33, 7])[0])
        n = min(n + (r.choice([-1, 1]) if r.random() < .1 else 0), 2**31 - 1)
        n = -n if r.random() < (.5 if self.profile == "ends" else .2) else n
        return r.choice([0, 1, -1, n]) if small and r.random() < .3 else n

    def c(self, kind, small=False):
        return literal(self.constant(kind, small), kind)

    def word(self, kind, last=False):
        name, of = self.names[-1] if last or self.r.random() < .45 else self.r.choice(self.names)
        return name if of == kind else f"({kind}) {name}"

    def condition(self):
        r = self.r
        (x, kind), (y, _) = r.choice(self.names), r.choice(self.names)
        other = y if r.random() < .5 else literal(r.choice([0, 0, 1, -1, self.constant(kind)]), kind)
        return f"{x} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {other}"

    def library(self, kind):
        r, x, y, d = self.r, self.word(kind), self.word(kind), self.c(kind)
        box = "Integer" if kind == "int" else "Long"
        index = lambda n: f"(int) Math.floorMod({x}, {literal(n, kind)})"  # noqa: E731
        return r.choice([
            f"{box}.numberOfTrailingZeros({x})", f"{box}.numberOfLeadingZeros({x})", f"{box}.bitCount({x})", f"{box}.signum({x})",
            f"{box}.highestOneBit({x})", f"{box}.lowestOneBit({x})", f"{box}.reverse({x})", f"{box}.reverseBytes({x})",
            f"{box}.rotateLeft({x}, {r.randint(1, 31)})", f"{box}.compare({x}, {y})", f"{box}.compareUnsigned({x}, {y})",
            f"{box}.divideUnsigned({x}, {d})", f"{box}.remainderUnsigned({x}, {d})", f"Math.max({x}, {y})", f"Math.min({x}, {d})",
            f"Math.floorMod({x}, {d})", f"Math.floorDiv({x}, {d})", f"{box}.toString({x}).length()", f"Math.clamp((long) {x}, -500, 500)",
            f"times({x}, {y})", f"times({x}, {d})", f"plus({x}, {y})", f"safe({x}, {y})", f"safe({x}, {d})", f"digits({x})", f"turned({x})",
            f"bytes({x})", f"buffer({x})", f"boxes({x}, {y})", f"Tables.SQUARES[{index(16)}]", f"Tables.SAME[{index(16)}]", f"Tables.DAYS[{index(12)}]"])

    # Arrays

    def over_arrays(self):
        r, lines = self.r, self.lines
        of, size = r.choice(("int",) + CELLS), r.randint(2, 6)
        wide, flags = "long" if of == "long" else "int", of == "boolean"
        cell = lambda: self.condition() if flags else self.word(wide) if of == wide else f"({of}) ({self.word(wide)})"  # noqa: E731
        plain = lambda: r.choice(["true", "false"]) if flags else literal(r.choice([0, 1, 7, 100]), wide)  # noqa: E731
        number = lambda read: f"{read} ? 1 : 0" if flags else read  # noqa: E731
        arrays = ["v"]
        lines.append(f"{of}[] v = {{{', '.join(cell() if r.random() < .6 else plain() for _ in range(size))}}};")
        at = lambda n=size: r.choice([f"(int) Math.floorMod({self.word('int')}, {n})", f"Math.floorMod({self.word('int')}, {n})", str(r.randrange(n))])  # noqa: E731
        if r.random() < .5:
            lines.append(f"{of}[] w = " + r.choice(["v.clone();", f"new {of}[{size}];", f"{self.condition()} ? v : new {of}[{size}];", "v;"]))
            arrays.append("w")
        for k in range(r.randint(2, 5)):
            v, w, i, j = r.choice(arrays), r.choice(arrays), at(), at()
            part = r.randint(1, size - 1)
            some = f"(int) Math.floorMod({self.word('int')}, {size - part + 1})"
            own = [f"{v}[{i}] ^= {cell()};", f"for (int i = 1; i < {v}.length; i++) {v}[i] |= {v}[i - 1];"] if flags else [
                f"{v}[{i}] += {self.word(wide)};", f"{v}[{i}]++;", f"for (int i = 1; i < {v}.length; i++) {v}[i] += {v}[i - 1];",
                f"for (int i = 1; i < {v}.length; i++) if ({v}[i - 1] > {v}[i]) {{ {of} t = {v}[i]; {v}[i] = {v}[i - 1]; {v}[i - 1] = t; }}"]
            lines.append(r.choice(own + [
                f"{v}[{i}] = {cell()};", f"{v}[{i}] = {cell()};", f"{v}[{i}] = {w}[{j}];", f"if ({self.condition()}) {v}[{i}] = {cell()};",
                f"System.arraycopy({v}, {some}, {w}, {r.randint(0, size - part)}, {part});", f"System.arraycopy({v}, {r.randint(0, size - part)}, {w}, {some}, {part});",
                f"Arrays.fill({v}, {r.randint(0, part)}, {part}, {cell()});", f"Arrays.fill({v}, {cell()});",
                f"for (int i = 0, j = {v}.length - 1; i < j; i++, j--) {{ {of} t = {v}[i]; {v}[i] = {v}[j]; {v}[j] = t; }}",
                f"try {{ {v}[(int) ({self.word('int')} % {size + 2})] = {cell()}; }} catch (ArrayIndexOutOfBoundsException e) {{ {v}[{i}] = {plain()}; }}"]))
            if r.random() < .3:
                lines.append(f"{wide} r{k} = {number(f'{v}[{j}]')};")
                self.names.append((f"r{k}", wide))
        for k in range(r.randint(1, 2)):
            v, w = r.choice(arrays), r.choice(arrays)
            kind, value = r.choice([(wide, number(f"{v}[{at()}]")), (wide, number(f"{v}[{at()}]")), ("int", f"Arrays.hashCode({v})"), ("int", f"Arrays.equals({v}, {w}) ? 1 : 0"),
                                    ("int", f"{v} == {w} ? {v}.length : -1"), ("long", f"sum({v})"), ("int", f"(Object) {v} instanceof {r.choice(CELLS)}[] ? 1 : 0")])
            lines.append(f"{kind} s{k} = {value};")
            self.names.append((f"s{k}", kind))

    # Floating point

    def real(self, wide):
        """A float, or a double, made of the numbers there are: from its encoding most of the time."""
        r = self.r
        x = lambda: self.word("long" if wide else "int")  # noqa: E731
        of = lambda: f"Double.longBitsToDouble({x()})" if wide else f"Float.intBitsToFloat({x()})"  # noqa: E731
        kind = "double" if wide else "float"
        c = r.choice(["1", "2", "0.5", "3", "0.1", "1e10", "-1", "0", "16777216", "1e-40", "7"]) + ("" if wide else "f")
        if wide and c == "1e-40":
            c = "1e-310"
        forms = [(8, of()), (6, f"({kind}) {self.word(r.choice(['int', 'long']))}"), (3, f"({kind}) {'Float.intBitsToFloat(' + self.word('int') if wide else 'Double.longBitsToDouble(' + self.word('long')})"),
                 (4, f"{of()} / 2"), (2, f"-{of()}"), (2, f"Math.abs({of()})"), (2, f"Math.max({of()}, {of()})"), (2, f"Math.min({of()}, {c})"),
                 (5, f"{of()} {r.choice('+-*/%')} {c}"), (4, f"{of()} {r.choice('+-*/%')} {of()}"),
                 (2, f"Math.signum({of()})"), (2, f"Math.copySign({of()}, {of()})"), (1, f"Math.ulp({of()})"), (1, f"Math.next{r.choice(['Up', 'Down'])}({of()})")]
        if wide:
            forms += [(1, f"Math.{name}({of()})") for name in ("sqrt", "floor", "ceil", "rint")]
        return r.choices([text for _, text in forms], [weight for weight, _ in forms])[0]

    def floating(self, kind):
        r, wide = self.r, self.r.random() < .5
        x, y, box, bits = self.real(wide), self.real(wide), *(("Double", "doubleToLongBits") if wide else ("Float", "floatToIntBits"))
        words = [f"({kind}) ({x})", f"({kind}) ({x})", f"{box}.compare({x}, {y})", f"{x} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {y} ? 1 : 0", f"{box}.isNaN({x}) ? 1 : 0",
                 f"{box}.isInfinite({x}) ? 2 : 0", f"Math.getExponent({x})", f"{box}.hashCode({x})"]
        if kind == "long" or not wide:
            words += [f"{box}.{bits}({x})", f"{box}.{bits}({x})", f"Math.round({x})"]
        return r.choice(words)

    def expression(self, kind):
        if self.profile == "library" and self.r.random() < .5:
            return self.library(kind)
        if self.profile == "floats" and self.r.random() < .6:
            return self.floating(kind)
        r, x, y = self.r, self.word(kind), self.word(kind)
        c, d, few = self.c(kind), self.c(kind), self.c(kind, small=True)
        forms = [
            (16, f"{x} * {c} + {y}"), (6, f"({x} * {c} + {few}) / {d}"), (6, f"({x} * {c} + {y}) / {d}"),
            (8, f"{x} / {d}"), (8, f"{x} % {d}"), (6, f"Math.floorDiv({x} + {few}, {d})"), (5, f"Math.floorMod({x}, {d})"),
            (5, f"{x} + {few}"), (5, f"{x} - {y}"), (4, f"Math.abs({x})"), (3, f"-{x}"),
            (4, f"{x} {r.choice(['>>', '>>>', '<<'])} {r.choice([1, 2, 3, 4, 5, 8, 16, 24, 31])}"),
            (3, f"{x} & {literal(r.choice([1, 3, 7, 15, 31, 255, 1023, 65535, -2, -8, -256]), kind)}"),
            (7, f"{self.condition()} ? {x} : {y}"), (4, f"{x} - {x} / {d} * {d}"),
            (3, f"common({x}, {literal(abs(self.constant(kind)), kind)})"),
            (3, f"few({x}, {y}, {r.choice([3, 5, 7, 11])})"), (4, f"{x} * {y}")]
        return r.choices([text for _, text in forms], [weight for weight, _ in forms])[0]

    def assign(self, name):
        r, kind = self.r, self.r.choice(["int", "long"])
        self.lines.append(f"{kind} {name} = {self.expression(kind)};")
        if r.random() < .18:
            self.lines.append(f"if ({self.condition()}) {name} {r.choice(['+=', '-=', '='])} {self.word(kind)};")
        self.names.append((name, kind))

    def last(self):
        r, kind = self.r, self.kind
        x, y = self.word(kind), self.word(kind, last=True)
        return r.choices([y, f"{x} * {self.c(kind)} + {y}", f"{y} - {x}"], [40, 40, 20])[0]

    def off(self, n):
        """A constant that is right most of the time."""
        return n if self.r.random() < .7 else n + self.r.choice([-1, 1, 7, -400])

    def take_apart(self):
        r, kind = self.r, self.r.choice(["int", "long", "long"])
        n = lambda value: literal(value, kind)  # noqa: E731
        x = self.names[0][0] if self.kinds[0] == kind else f"({kind}) a"
        if r.random() < .4:
            x += f" {r.choice('+-')} " + ("b" if self.kinds[1] == kind else f"({kind}) b")
        days = f"z - ({n(365)} * y + y / {n(4)} - y / {n(100)} + y / {n(400)})"
        shape = r.choices(["years", "cycles", "units"], [45, 35, 20])[0]
        if shape == "years":
            k, c, d = r.choice([(400, 591, 146097), (4, 3, 1461), (4, 3, 146097), (400, 0, 146097), (5, 2, 153), (100, 99, 36525),
                                (12, 5, 367), (7, 3, 1000), (3, 0, 500), (100, 0, 1461)])
            z, y = f"{x} + {n(self.off(r.choice([0, 719468, 719528, -60, 1000])))}", f"({n(k)} * z + {n(self.off(c))}) / {n(self.off(d))}"
            q = days if r.random() < .5 else f"z - ({n(d)} * y + {n(self.off(0))}) / {n(k)}"
            m = f"(q * {n(5)} + {n(self.off(2))}) / {n(self.off(153))}"
        elif shape == "cycles":
            d = r.choice([146097, 1461, 604800, 86400, 36524, 5000, 12])
            z = f"{x} + {n(self.off(r.choice([0, 719468, 1000, -3])))}"
            y, q = r.choice([(f"Math.floorDiv(z, {n(d)})", f"Math.floorMod(z, {n(d)})"), (f"z / {n(d)}", f"z % {n(d)}")])
            parts = [n(self.off(max(1, d // 100))), n(self.off(max(2, d // 4))), n(self.off(d)), n(self.off(365))]
            m = "(q - q / {} + q / {} - q / {}) / {}".format(*parts)
        else:
            unit, d = r.choice([(1000, 86400000), (60, 3600), (3600, 86400), (1000, 60000), (86400, 604800), (24, 168)])
            z = f"{x} * {n(r.choice([1, 1, unit, unit - 1]))} + {n(self.off(r.choice([0, 500, -1])))}"
            y, q = f"Math.floorDiv(z, {n(unit)})", f"Math.floorMod(z, {n(self.off(d))}) / {n(unit)}"
            m = r.choice([f"z / {n(d)}", f"Math.floorDiv(y, {n(d // unit)})", f"y % {n(d // unit)}"])
        self.lines += [f"{kind} z = {z};", f"{kind} y = {y};", f"{kind} q = {q};"]
        if shape == "years" and r.random() < .5:
            self.lines.append(f"if (q < 0) {{ y--; q = {days}; }}")
        self.lines.append(f"{kind} m = {m};")
        if r.random() < .3:
            self.lines.append(f"if (m {r.choice(['>', '<', '=='])} {n(r.choice([0, 9, 10, 11, 1]))}) y{r.choice(['++', '--'])};")
        self.names += [(name, kind) for name in "zyqm"]

    def identity(self):
        """One for the pairs on which two ways to compute a number differ, else zero."""
        r, kind = self.r, self.r.choice(["int", "long"])
        n = lambda value: literal(value, kind)  # noqa: E731
        x, d, e, k, s = self.word(kind, last=True), r.choice(SMALL + LARGE), r.choice(SMALL), r.choice(SMALL + LARGE), r.randint(1, 12)
        c, places = r.choice([0, 1, -1, d - 1, d, -d, r.choice(LARGE)]), r.choice([16, 20, 32, 36])
        times = (1 << places) // d + r.choice([0, 1, 1])
        one, other = r.choice([
            (f"{x} / {n(d)} / {n(e)}", f"{x} / {n(self.off(d * e))}"),
            (f"Math.floorDiv({x} + {n(k * d)}, {n(d)})", f"Math.floorDiv({x}, {n(d)}) + {n(self.off(k))}"),
            (f"{x} % {n(d)}", f"{x} - {x} / {n(d)} * {n(d)}"),
            (f"Math.floorMod({x}, {n(d)})", f"({x} % {n(d)} + {n(d)}) % {n(d)}"),
            (f"Math.abs({x}) / {n(d)}", f"({x} < 0 ? -({x} / {n(d)}) : {x} / {n(d)})"),
            (f"({x} * {n(k)} + {n(c)}) / {n(k)}", f"{x} + {n(c)} / {n(k)}"),
            (f"{x} * {n(k)} / {n(d * k)}", f"{x} / {n(self.off(d))}"),
            (f"{x} / {n(d)} * {n(d)} + {x} % {n(d)}", x),
            (f"Math.floorDiv(Math.floorDiv({x}, {n(d)}), {n(e)})", f"Math.floorDiv({x}, {n(d * e)})"),
            (f"{x} / {n(d)} % {n(e)}", f"{x} % {n(d * e)} / {n(d)}"),
            (f"{x} * {n(k)} % {n(d)}", f"{x} % {n(d)} * {n(k)} % {n(d)}"),
            (f"({x} >> {s})", f"Math.floorDiv({x}, {n(1 << s)})"),
            (f"({x} & {n((1 << s) - 1)})", f"Math.floorMod({x}, {n(1 << s)})"),
            (f"({x} * {n(times)} >> {places})" if kind == "long" else f"(int) ((long) {x} * {times}L >> {places})", f"{x} / {n(d)}"),
            (f"common({x}, {n(d)})", f"common({x} % {n(d)}, {n(d)})"),
            (f"common({x}, {n(d)}) / {n(e)}", f"common({x} / {n(e)}, {n(max(1, d // e))})"),
            (f"few({x}, {self.word(kind)}, 5) % {n(d)}", f"few({x} % {n(d)}, {self.word(kind)}, 5) % {n(d)}")])
        return f"{one} == {other} ? 0 : 1"

    # What is written out

    def source(self):
        (k, l), body = self.kinds, "".join(f"        {line}\n" for line in self.lines)
        return f"    static {self.kind} f{self.number}({k} a, {l} b) {{\n{body}        return {self.result};\n    }}\n"

    def trial(self):
        (k, l), ends = self.kinds, ", ".join(literal(n, "long") for limits in self.ranges for n in limits)
        return (f"        all.add(pool.submit(() -> tried({self.number}, {ends}, "
                f"(a, b) -> Arithmetic.f{self.number}(({k}) a, ({l}) b))));\n")

    def guard(self):
        return " && ".join(f"{name} >= {literal(low, kind)} && {name} <= {literal(high, kind)}"
                           for name, kind, (low, high) in zip("ab", self.kinds, self.ranges))


def methods(profile, seed, count):
    r = random.Random(f"{profile} {seed}")
    return [Method(i, profile, r) for i in range(count)]


def claims(method, said):
    """The claims about a method for which the JVM gave these numbers, and whether each is true."""
    rare, _, absent, least, greatest = map(int, said.split())
    n = lambda value: literal(value, method.kind)  # noqa: E731
    found = [("never its rarest", f"result != {n(rare)}", False),
             ("between its ends", f"result >= {n(least)} && result <= {n(greatest)}", True)]
    if -END[method.kind] <= absent < END[method.kind] and absent > rare:
        found.append(("never an absent one", f"result != {n(absent)}", True))
    if least < greatest:
        found.append(("below its greatest", f"result < {n(greatest)}", False))
    return found


def contradicts(verdict, true):
    """Whether an answer is wrong. An open one is not."""
    return verdict in DECIDED and (verdict == "verified") != true


def tried(chosen, java, folder, threads):
    """What the JVM says of each method: five numbers, or that one of its inputs throws."""
    classes = folder / "classes"
    head, rest = {"library": ("import java.nio.*;\n\n" + HELPERS + LIBRARY, TABLES), "arrays": ("import java.util.Arrays;\n\n" + HELPERS + ARRAYS, "")}.get(chosen[0].profile, (HELPERS, ""))
    (folder / "Arithmetic.java").write_text(head + "\n".join(m.source() for m in chosen) + "}\n" + rest)
    (folder / "Tried.java").write_text(TRIED % (len(chosen), "".join(m.trial() for m in chosen)))
    subprocess.run([java / "javac", "-proc:none", "-parameters", "-g", "-d", classes, folder / "Arithmetic.java", folder / "Tried.java"], check=True)
    run = subprocess.run([java / "java", "-Xmx1500m", "-XX:+UseSerialGC", "-cp", classes, "Tried", str(threads)], check=True, capture_output=True, text=True)
    return run.stdout.splitlines()


def ask(checker, home, folder, method, claim, seconds):
    command = [checker, "prove", f"Arithmetic#f{method.number}", "--classes", folder / "classes", "--allow-non-public", "--assume", method.guard(),
               "--assert", claim, "--engine", "native", "--gaps", "strict", "--unwind", "128", "--timeout", str(seconds), "--json"]
    # The checker runs the bytecode of the JDK that it finds, and that has to be the one it is compared with.
    run = subprocess.run([str(part) for part in command], capture_output=True, text=True, env={**os.environ, "JAVA_HOME": str(home)})
    try:
        answer = json.loads(run.stdout)
    except ValueError:
        return {"verdict": "no answer", "problem": (run.stdout + run.stderr)[-500:]}
    return answer[0] if isinstance(answer, list) else answer


def compare(checker, home, profile, seed, count, seconds, jobs):
    """One seed's methods, as a row of counts and the answers that are wrong."""
    chosen, wrong = methods(profile, seed, count), []
    answers, rules, reasons = collections.Counter(), collections.Counter(), collections.Counter()
    with tempfile.TemporaryDirectory(prefix="arithmetic-") as work, ThreadPoolExecutor(jobs) as pool:
        folder = Path(work)
        said = tried(chosen, Path(home) / "bin", folder, min(jobs, 4))
        asked = [(m, line, *claim) for m, line in zip(chosen, said) if line != LEFT_OUT for claim in claims(m, line)]
        began = time.monotonic()
        given = pool.map(lambda question: ask(checker, home, folder, question[0], question[3], seconds), asked)
        for (m, line, name, claim, true), answer in zip(asked, given):
            verdict, native = answer.get("verdict"), (answer.get("search") or {}).get("native") or {}
            answers[f"{name}: {verdict}"] += 1
            rules.update(rule for rule in RULES if native.get(rule))
            if verdict not in DECIDED:
                reasons[re.sub(r"\d+", "N", str(answer.get("problem")))[:200]] += 1
            if contradicts(verdict, true) or verdict == "no answer":
                inputs = [i.get("value") for i in (answer.get("counterexample") or {}).get("inputs", [])]
                wrong.append({"profile": profile, "seed": seed, "method": m.source(), "guard": m.guard(), "claim": claim, "true": true,
                              "answer": verdict, "inputs": inputs, "jvm": line, "problem": answer.get("problem")})
    return {"profile": profile, "seed": seed, "methods": len(chosen), "leftOut": said.count(LEFT_OUT), "questions": len(asked),
            "seconds": round(time.monotonic() - began, 1), "answers": dict(sorted(answers.items())), "rules": dict(sorted(rules.items())),
            "open": dict(reasons.most_common())}, wrong


def seeds(text):
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checker", type=Path, default=os.environ.get("JVMCONTRACT"), help="the jvmcontract binary (default: $JVMCONTRACT)")
    parser.add_argument("--profile", choices=PROFILES, action="append", help="may be repeated (default: all)")
    parser.add_argument("--seeds", type=seeds, default=range(1, 2), metavar="N[-M]")
    parser.add_argument("--methods", type=int, default=100, help="how many a seed has")
    parser.add_argument("--seconds", type=int, default=5, help="the checker's limit for a claim")
    parser.add_argument("--jobs", type=int, default=4, help="how many claims are asked at once")
    parser.add_argument("--java-home", type=Path, help="the JDK to compile and compare with, which the checker reads too (default: $JAVA_HOME, or the one of javac)")
    parser.add_argument("--out", type=Path, help="a folder for summary.json")
    args = parser.parse_args(argv)
    home = args.java_home or os.environ.get("JAVA_HOME") or (javac := shutil.which("javac")) and Path(javac).resolve().parents[1]
    if not args.checker or not home:
        parser.error("name the checker and a JDK")
    rows, wrong, reasons = [], [], collections.Counter()
    for profile in args.profile or PROFILES:
        for seed in args.seeds:
            row, found = compare(args.checker, home, profile, seed, args.methods, args.seconds, args.jobs)
            rows.append(row)
            wrong += found
            reasons.update(row["open"])
            decided = sum(n for name, n in row["answers"].items() if name.endswith(DECIDED))
            print(f"{profile:11} seed {seed}: {row['methods']} methods, {row['questions']} claims, {decided} decided, {len(found)} wrong, {row['seconds']} s", flush=True)
    for reason, times in reasons.most_common(5):
        print(f"open {times:6}: {reason}")
    for one in wrong:
        print(f"\nWRONG: {one['answer']} for a {'true' if one['true'] else 'false'} claim\n{one['method']}    {one['guard']}\n    {one['claim']}")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        with open(args.checker, "rb") as binary:
            digest = hashlib.file_digest(binary, "sha256").hexdigest()
        release = (Path(home) / "release").read_text().splitlines()
        summary = {"checker": digest, "java": next((line for line in release if line.startswith("JAVA_RUNTIME_VERSION")), None),
                   "seconds": args.seconds, "jobs": args.jobs, "rows": rows, "wrong": wrong}
        (args.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
