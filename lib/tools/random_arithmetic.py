#!/usr/bin/env python3
"""Compare the tool's own checker with a JVM on random methods.

    python3 lib/tools/random_arithmetic.py --checker lib/target/release/jvmcontract --profile ends --seeds 1-4

A random method takes two integers through divisions, remainders, sums, choices and loops of remainders, or through
objects, text, collections and long loops. A JVM tries every pair of values that its guard allows, so all that it can
return is known. The checker is then asked true and false claims. Two are true: no pair gives a certain value next to one
that some pair gives, and every result lies between the least and the greatest. Two are false: the method never returns
its rarest value, and it stays below its greatest. A method with loops is asked for more. A wrong answer is a defect in
the checker, and the command exits with one. So it does where the checker's own interpreter does not confirm a
counterexample, since one of the two is wrong then. Any other open answer is counted and is no defect.

With --pairs the checker compares two versions of each method. The second has a small edit: another number or operator, a
result for one input alone, two lines in the other order, or the same thing computed in another way, as an optimization
does. The JVM tries both on every input, so it is known whether they ever differ. With a small --unwind the loops of every
profile go on past the bound, where the checker needs an invariant.

The profiles choose what the methods look like:

    plain       up to 400,000 values of one number and up to 40 of the other
    wide        up to three million values, with the divisors that calendars use
    calendar    the first lines take a number apart as a calendar does, some with a constant that is wrong
    years       a count up to a year and the next one, by quotients of both, some with a formula for each side of a limit
    ends        both numbers near an end of the int or long range, where arithmetic wraps
    edges       numbers near zero beside constants near an end of the range
    identities  whether two ways to compute one thing agree, many of which differ on a few numbers
    paths       the same numbers divided in several branches, each of which knows something else of them
    divisors    common divisors by remainders or by subtracting and halving, in many forms, and fractions in lowest terms
    zeros       quotients and remainders by numbers that are zero on a few inputs, where another path has a number of its own
    library     half of it the JDK's integer methods, overflow checks, tables, bytes read as words, boxes and digits
    arrays      small arrays of integers and booleans, written, copied, filled, swapped and shared at computed places
    floats      half of it conversions, comparisons and arithmetic of floats and doubles, near the values where they change
    objects     objects that point to each other, overridden methods, casts, exceptions with finally, switches and lambdas
    strings     text made of the numbers, compared, cut, searched and read again
    collections maps, sets and lists of boxed numbers, enums, nested arrays and recursion
    inputs      an array or a String as the first input, of every length up to three and with every content from a few values
    loops       loops that go round more often than they are unwound, which the checker closes with an invariant
    whole       numbers of any size, taken apart as a clock does or added up and multiplied by the largest factors

The last profile leaves out no value, because some rules are used only for more values than a JVM can try. The JVM runs each
of its methods at three inputs, near zero, a power of two or an end of the range or anywhere. Each claim is about one of them:
that the method returns something else there, and that it returns what it does. So a rule that loses inputs shows. It has no
--pairs, since a few inputs do not show that two versions agree.

With JVMCONTRACT_CHECK_STEPS=1 the checker holds each of its steps to real arithmetic and stops at a wrong one, which
counts as a wrong answer. It finds more than the answers show.

A seed gives the same methods every time. summary.json in --out has the counts, the reasons that claims stay open for,
the checker's digest and settings and the source of every method that was answered wrongly.
"""
import argparse
import collections
from concurrent.futures import ThreadPoolExecutor
import copy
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

PROFILES = ("plain", "wide", "calendar", "years", "ends", "edges", "identities", "paths", "divisors", "zeros", "library", "arrays", "floats", "objects", "strings", "collections", "inputs", "loops", "whole")
SMALL = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 16, 20, 24, 25, 30, 31, 32, 60, 64, 100, 127, 128]
LARGE = [255, 256, 365, 366, 400, 719, 1000, 1024, 1440, 1461, 3600, 4096, 7200, 10000, 36524, 36525, 65535, 65536,
         86400, 100000, 146097, 604800, 1000000]
HUGE = [2**30, 2**31 - 1, 10**9, 86400000, 715827883, 1431655765, 306783379]
CALENDAR = [1461, 36524, 36525, 146097, 86400, 604800, 400, 100, 365, 366, 1440, 1000, 153, 5000, 7, 12, 30, 60, 24, 4]
RULES = ("quotients", "common_divisors", "cycles", "reciprocals_proved", "read_backs_proved", "inputs_tried", "calls_drawn", "loops", "step_checks")
END = {"int": 2**31, "long": 2**63}
# Encodings about which floats and doubles change: zero, the least normal one, one, where the last bit counts one, two to
# the 31 and 63, infinity and a NaN. Each has a negative twin.
FLOATS = {"int": [0, 0x00800000, 0x3f800000, 0x4b000000, 0x4f000000, 0x5f000000, 0x7f800000, 0x7fc00000],
          "long": [0, 1 << 52, 0x3ff << 52, 0x433 << 52, 0x41e << 52, 0x43e << 52, 0x7ff << 52, 0x7ff8 << 48]}
CELLS = ("int", "long", "byte", "short", "char", "boolean")
PROGRAMS = ("objects", "strings", "collections", "inputs", "loops")
LEFT_OUT = "throws"
UNWIND = {"loops": 6}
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
ZEROS = """    static long by(long x, long y, long other) { return y != 0 ? x / y : other; }
    static int by(int x, int y, int other) { return y != 0 ? x / y : other; }
    static long left(long x, long y, long other) { if (y == 0) return other; return x % y; }
    static int left(int x, int y, int other) { if (y == 0) return other; return x % y; }
    static long caught(long x, long y, long other) { try { return x / y; } catch (ArithmeticException e) { return other; } }
    static int caught(int x, int y, int other) { try { return x % y; } catch (ArithmeticException e) { return other; } }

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
    static long boxes(long x, long y) { Long p = x, q = y; return p == q ? 1 : p.equals(y) ? 2 : p.hashCode() - q; }

"""
ARRAYS = """    static long sum(int[] v) { long s = 0; for (int x : v) s = 3 * s + x; return s; }
    static long sum(long[] v) { long s = 0; for (long x : v) s = 3 * s + x; return s; }
    static long sum(byte[] v) { long s = 0; for (byte x : v) s = 3 * s + x; return s; }
    static long sum(short[] v) { long s = 0; for (short x : v) s = 3 * s + x; return s; }
    static long sum(char[] v) { long s = 0; for (char x : v) s = 3 * s + x; return s; }
    static long sum(boolean[] v) { long s = 0; for (boolean x : v) s = 3 * s + (x ? 1 : 0); return s; }

"""
OBJECTS = """    static class Node {
        int n;
        long w;
        Node next;
        Node(int n, Node next) { this.n = n; this.next = next; }
        int size() { return n; }
        int total() { int sum = 0, i = 0; for (Node at = this; at != null && i < 4; at = at.next, i++) sum = 31 * sum + at.size(); return sum; }
        @Override public boolean equals(Object o) { return o instanceof Node && ((Node) o).size() == size(); }
        @Override public int hashCode() { return 7 * n + 1; }
    }
    static class Far extends Node {
        int n;
        Far(int n, Node next) { super(n / 2, next); this.n = n; }
        @Override int size() { return n - super.n; }
        int both() { return super.size() + size(); }
    }
    static class Halt extends RuntimeException {
        final int code;
        Halt(int code) { super(null, null, false, false); this.code = code; }
    }
    interface Step {
        int go(int x);
        default int twice(int x) { return go(go(x)); }
    }
    static int what(Object o) { return o == null ? 0 : o.getClass() == Node.class ? 1 : o instanceof Far ? 2 : o instanceof Integer ? (Integer) o : 4; }
    static int down(int x) { if (x % 5 == 0) throw new Halt(x); return x / (x % 3); }
    static int under(int x, int y) {
        if (x > y) throw new IllegalStateException(String.format("%d is not under %,d", x, y));
        return y - x;
    }

"""
TEXT = """    static String cut(int x, int y) {
        StringBuilder all = new StringBuilder(8);
        all.append(x).append((char) ('a' + (y & 7))).append(y);
        if (all.length() > 5) all.delete(1, 3);
        all.setCharAt(0, 'q');
        return all.toString();
    }
    static int read(String s) {
        try { return Integer.parseInt(s); } catch (NumberFormatException e) { return -s.length(); }
    }
    static int named(String s) {
        switch (s) { case "n1": case "10": return 4; case "0": return 5; case "same": return 6; case "short": return 7; default: return s.isEmpty() ? 8 : 9; }
    }

"""
COLLECTIONS = """    enum Color {
        RED(2), GREEN(3), BLUE(5), GRAY(-1);
        final int weight;
        Color(int weight) { this.weight = weight; }
        Color next() { return values()[(ordinal() + 1) % 4]; }
    }
    static int total(Iterable<Integer> all) { int sum = 7; for (int x : all) sum = 31 * sum + x; return sum; }
    static int total(Map<Integer, Integer> all) { int sum = 5; for (Map.Entry<Integer, Integer> e : all.entrySet()) sum = 31 * sum + 7 * e.getKey() + e.getValue(); return sum; }
    static int or(Integer x, int other) { return x == null ? other : x; }
    static int part(Color c) { switch (c) { case RED: return 10; case BLUE: return c.weight; default: return -c.ordinal(); } }
    static int calls(int n) { return n < 2 ? n : calls(n - 1) + calls(n - 2); }
    static int sum(int... all) { int sum = 0; for (int x : all) sum = 3 * sum + x; return sum; }

"""
INPUTS = """    static int largest(int[] v) { int most = Integer.MIN_VALUE; for (int x : v) if (x > most) most = x; return most; }
    static int largest(char[] v) { int most = 0; for (char x : v) most = Math.max(most, x); return most; }
    static int found(int[] v, int x) { for (int i = 0; i < v.length; i++) if (v[i] == x) return i; return -1; }
    static int found(char[] v, int x) { int at = v.length; while (--at >= 0 && v[at] != x) { } return at; }
    static int runs(String v) { int runs = 1; for (int i = 1; i < v.length(); i++) if (v.charAt(i) != v.charAt(i - 1)) runs++; return runs; }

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

    /** The array with this number, of those that hold `width` values from `low` on, the shorter ones first. */
    static long[] cells(long number, long low, int width) {
        int n = 0;
        for (long many = 1; number >= many; many *= width) { number -= many; n++; }
        long[] v = new long[n];
        for (int i = 0; i < n; i++, number /= width) v[i] = low + number %% width;
        return v;
    }
    static int[] intOf(long[] v) { int[] w = new int[v.length]; for (int i = 0; i < w.length; i++) w[i] = (int) v[i]; return w; }
    static long[] longOf(long[] v) { return v; }
    static byte[] byteOf(long[] v) { byte[] w = new byte[v.length]; for (int i = 0; i < w.length; i++) w[i] = (byte) v[i]; return w; }
    static short[] shortOf(long[] v) { short[] w = new short[v.length]; for (int i = 0; i < w.length; i++) w[i] = (short) v[i]; return w; }
    static char[] charOf(long[] v) { char[] w = new char[v.length]; for (int i = 0; i < w.length; i++) w[i] = (char) v[i]; return w; }
    static boolean[] booleanOf(long[] v) { boolean[] w = new boolean[v.length]; for (int i = 0; i < w.length; i++) w[i] = v[i] == 1; return w; }
    static String StringOf(long[] v) { return new String(charOf(v)); }

    /** On how many inputs two versions differ, in what they return or in the class of what they throw. */
    static void compared(int i, long a0, long a1, long b0, long b1, Method before, Method after) {
        long apart = 0;
        String first = "";
        for (long b = b0; ; b++) {
            for (long a = a0; ; a++) {
                long x = 0, y = 0;
                Throwable s = null, t = null;
                try { x = before.at(a, b); } catch (RuntimeException e) { s = e; }
                try { y = after.at(a, b); } catch (RuntimeException e) { t = e; }
                boolean same = s == null && t == null ? x == y : s != null && t != null && s.getClass().getSimpleName().equals(t.getClass().getSimpleName());
                if (!same && apart++ == 0) first = " " + a + " " + b;
                if (a == a1) break;
            }
            if (b == b1) break;
        }
        SAID[i] = apart + first;
    }

    /** What a method returns at some pairs. */
    static void at(int i, Method method, long... pairs) {
        SAID[i] = "";
        try {
            for (int n = 0; n < pairs.length; n += 2) SAID[i] += (n == 0 ? "" : " ") + method.at(pairs[n], pairs[n + 1]);
        } catch (RuntimeException e) {
            SAID[i] = "throws";
        }
    }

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
        } catch (RuntimeException e) {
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
        int[] ends = new int[8];
        for (long one : all) ends[(int) one & 7]++;
        for (int times8 : ends) SAID[i] += " " + times8;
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
        self.number, self.profile, self.r, self.given, self.helper = number, profile, r, None, ""
        whole = profile == "whole"
        self.kinds = [r.choice(["int", "long", "long"] if whole else ["int", "int", "long"]) for _ in "ab"]
        self.ranges = [(-END[kind], END[kind] - 1) for kind in self.kinds] if whole else [self.range(n, kind) for n, kind in zip(self.sizes(), self.kinds)]
        if profile == "inputs":
            self.give()
        self.names = list(zip("ab", self.kinds))[bool(self.given):]
        self.lines = []
        if profile == "calendar":
            self.take_apart()
        if profile in ("years", "paths", "divisors", "zeros", "arrays", "whole") + PROGRAMS:
            getattr(self, "over_" + profile)()
        few = {"calendar": (1, 3), "years": (0, 1), "identities": (0, 2), "paths": (0, 0), "divisors": (0, 0), "zeros": (0, 0), "ends": (1, 4), "arrays": (0, 2), "floats": (1, 4), "objects": (0, 2), "strings": (0, 1), "collections": (0, 1), "inputs": (0, 1), "loops": (0, 1), "whole": (0, 1)}.get(profile, (2, 7))
        for i in range(r.randint(*few)):
            self.assign(f"v{i}")
        self.kind = r.choice(["int", "long"])
        self.result = self.identity() if profile == "identities" else self.all() if profile in ("years", "paths", "divisors", "zeros", "whole") + PROGRAMS else self.last()

        self.inputs = [tuple(self.anywhere(kind) for kind in self.kinds) for _ in range(3)] if whole else []

    # The inputs

    def anywhere(self, kind):
        """A number of any size, most of them where a rule may be off by one or run out of bits."""
        r, end = self.r, END[kind]
        n = r.choice([r.choice([0, 1, -1, 2]), r.choice([-end, 1 - end, end - 2, end - 1]), r.choice([-1, 1]) * (end - r.choice(SMALL + LARGE + HUGE)),
                      r.choice([-1, 1]) * (1 << r.randrange(end.bit_length() - 1)) + r.choice([-1, 0, 1]), r.choice([-1, 1]) * r.getrandbits(r.randint(1, end.bit_length() - 1)), r.randrange(-end, end)])
        return max(-end, min(n, end - 1))

    def sizes(self):
        r = self.r
        if self.profile in ("wide", "calendar", "years"):
            return r.choice([300_000, 700_000, 1_500_000, 3_000_000]), r.choice([1, 2, 3])
        few = r.choice([1, 2, 7, 13, 16, 40])
        if self.profile in ("paths", "divisors"):
            return r.choice([(40, 200), (300, 40), (1000, 40), (3000, 20), (20_000, 8), (100_000, 3)])
        if self.profile == "zeros":
            return r.choice([(3000, 40), (20_000, 8), (100_000, 4), (400_000, 1)])
        if self.profile in PROGRAMS:
            return r.choice([(40, 8), (300, 4), (1000, 1), (5000, 2), (20_000, 1)])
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
        if self.profile in ("wide", "calendar", "years") and r.random() < .55:
            return r.choice([1, 1, -1]) * r.choice(CALENDAR)
        if self.profile in ("edges", "whole") and r.random() < .35:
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

    # The same words on several paths

    def over_paths(self):
        """Divides a few words by a few numbers in several branches, so that what one path knows of a division meets the others."""
        r, kind = self.r, self.r.choice(["int", "long"])
        n = lambda value: literal(value, kind)  # noqa: E731
        a, b = (name if of == kind else f"({kind}) {name}" for name, of in self.names)
        values = self.ranges[1][1] - self.ranges[1][0] + 1
        d, e = r.choice([k for k in SMALL if k < values] if values > 2 and r.random() < .75 else SMALL + [1000]), r.choice(SMALL)
        by = lambda: n(r.choice([d, d, d, d * e, e, -d]))  # noqa: E731
        times = lambda: n(d * r.choice([1, 1, 2, 3, -1, e]) + r.choice([0, 0, 0, 0, 1]))  # noqa: E731
        self.lines += [f"{kind} s = {a} * {times()} + {b};", f"{kind} t = {r.choice(['Math.abs(s)', 'Math.abs(s)', 's < 0 ? -s : s', '-s', f'{b} < 0 ? -s : s', f's / {by()}', f's % {by()}', f'Math.abs({b})'])};"]
        words = ["s", "t", "t", b, a]

        def told():
            """What a branch asks of the words, half of it whether the small part of the sum is a remainder."""
            w, c = r.choice(words), n(r.choice([0, 0, 1, d, d - 1, d * e, r.choice(LARGE)]))
            return r.choice([f"{b} >= 0 && {b} < {n(d)}", f"{b} >= 0 && {b} < {n(d)} && {a} > {n(-1000)}", f"{b} < {n(d)}", f"{w} % {by()} == 0", f"{w} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {c}", f"{w} >= 0 && {w} <= {c}"])

        def part():
            w, x, y = r.choice(words), r.choice(words), r.choice(words)
            return r.choice([f"{w} / {by()}", f"{w} / {by()}", f"{w} % {by()}", f"({x} * {times()} + {w}) / {by()}", f"({x} * {times()} + {w}) / {by()} - {x}", f"({x} * {times()} + {w}) % {by()}", f"({w} + {n(r.choice([1, d, d - 1, -d]))}) / {by()}",
                             f"Math.floorDiv({w}, {by()})", f"Math.floorMod({w}, {by()})", f"{w} - {w} / {by()} * {by()}", f"{w} / {by()} / {n(e)}", f"{w} / {by()} * {by()}", f"({w} % {by()} == 0 ? {x} : {y})",
                             f"common({w}, {n(d)})", f"{w} / common({w}, {n(d * e)})", f"Math.abs({w}) / {by()}", f"({w} < 0 ? -{w} : {w}) % {by()}", f"few({w}, {x}, 5)", n(r.choice([0, 1, d]))])

        for k in range(r.randint(1, 3)):
            branches = [f"if ({told()}) r{k} = {part()};" for _ in range(r.randint(1, 3))]
            self.lines += [f"{kind} r{k} = 0;", " else ".join(branches + [f"r{k} = {part()};"])]
            self.names.append((f"r{k}", kind))
            words.append(f"r{k}")
        if r.random() < .4:
            self.lines.append(f"{kind} o = {part()};")
            self.names.append(("o", kind))

    # Common divisors

    def common_divisor(self, kind):
        """A method that finds the common divisor of two numbers, or something close to it, by subtracting and halving. It always ends."""
        r, box, one = self.r, {"int": "Integer", "long": "Long"}[kind], {"int": "1", "long": "1L"}[kind]
        negative, form = r.random() < .3, r.randrange(4)
        even = lambda x: r.choice([f"({x} & 1) == 0", f"({x} & 1) == 0", f"{x} % 2 == 0"])  # noqa: E731
        half = lambda x: r.choice([f"{x} >>= 1;", f"{x} /= 2;", f"{x} = {x} / 2;"] + ([] if negative else [f"{x} >>>= 1;"]))  # noqa: E731
        odd = lambda x: r.choices([f"while ({even(x)}) {half(x)}", f"{x} >>= {box}.numberOfTrailingZeros({x});", f"if ({even(x)}) {half(x)}", f"for (int i = 0; i < 2 && {even(x)}; i++) {half(x)}"], [60, 25, 8, 7])[0]  # noqa: E731
        lines = [f"if (a == {box}.MIN_VALUE || b == {box}.MIN_VALUE) return -8;", r.choice(["if (a == 0 || b == 0) return a + b;", "if (a == 0) return b; if (b == 0) return a;"])]
        if negative:
            lines.append("if (a > 0) a = -a; if (b > 0) b = -b;")
        else:
            lines.append(r.choice(["a = Math.abs(a); b = Math.abs(b);", "if (a < 0) a = -a; if (b < 0) b = -b;", "a = a < 0 ? -a : a; b = b < 0 ? -b : b;"]))
        lines.append(r.choices(["int k = 0; while ((a & 1) == 0 && (b & 1) == 0) { a /= 2; b /= 2; k++; }", f"int k = Math.min({box}.numberOfTrailingZeros(a), {box}.numberOfTrailingZeros(b)); a >>= k; b >>= k;",
                                "int k = 0; for (; ((a | b) & 1) == 0; k++) { a >>= 1; b >>= 1; }", "int k = 0;"], [35, 35, 20, 10])[0])
        lines.append(f"while ((a & 1) == 0) {half('a')} while (b % 2 == 0) {half('b')}")
        larger, more = "<" if negative else ">", r.choice([" n++;", " if (b == 1) break;"]) if r.random() < .12 else ""
        lines.append("int n = 0;" if "n++" in more else "")
        if form == 0:
            lines.append(f"while (a != b) {{ if (a {larger} b) {{ a -= b; {odd('a')} }} else {{ b -= a; {odd('b')} }}{more} }}")
        elif form == 1 and not negative:
            lines.append(f"while (a != b) {{ {kind} d = a - b; b = Math.min(a, b); a = Math.abs(d); {odd('a')}{more} }}")
        elif form == 2 and not negative:
            lines.append(f"while (a != b) {{ {kind} d = a - b, m = d & (d >> ({box}.SIZE - 1)); a = d - m - m; b += m; {odd('a')}{more} }}")
        else:
            lines.append(f"do {{ {odd('b') if 'while' in (inner := odd('b')) else inner} if (a {'<' if negative else '>'} b) {{ {kind} t = b; b = a; a = t; }} b = b - a;{more} }} while (b != 0);")
        done = f"(-a) * ({one} << k)" if negative else r.choice(["a << k", f"a * ({one} << k)"])
        lines.append(f"return {done}{' + n' if 'n++' in more else ''};")
        return "".join(f"        {line}\n" for line in lines if line)

    def over_divisors(self):
        r, kind = self.r, self.r.choice(["int", "int", "long"])
        n, name = lambda value: literal(value, kind), f"g{self.number}"  # noqa: E731
        self.helper = f"    static {kind} {name}({kind} a, {kind} b) {{\n{self.common_divisor(kind)}    }}\n"
        a, b = (x if of == kind else f"({kind}) {x}" for x, of in self.names)
        d, e = r.choice(SMALL + [45, 60, 360, 1000]), r.choice(SMALL)
        known = r.choice([n(d), n(d), n(d), n(-d), f"({b} < 0 ? {n(d)} : {n(e)})", f"({b} & 3) + {n(d)}"])
        x = r.choice([a, a, a, f"{a} * {n(e)}", f"{a} + {b}", f"-{a}", f"{a} / {n(e)}"])
        self.lines += [f"{kind} x = {x}, y = {known};", f"{kind} g = {r.choice([f'{name}(x, y)', f'{name}(x, y)', f'{name}(y, x)', f'common(x, Math.abs(y))'])};"]
        self.names += [("x", kind), ("g", kind)]
        for k in range(r.randint(1, 3)):
            z = r.choice(["x", "y", a])
            form = r.choice([f"g == 0 ? {n(-1)} : {z} / g", f"g == 0 ? 0 : {z} % g", f"g == 0 ? 0 : {z} / g * g", f"{name}({z} / {n(e)}, {n(d)})", f"g == 0 ? 7 : {name}({z} / g, {n(e)})", f"common(g, {n(d)})",
                             f"times({z}, {n(e)})", f"g == 0 ? 1 : times(x / g, {n(-e)}) / common(times(x / g, {n(-e)}), Math.abs(y / g) + 1)", f"g * {n(e)}", f"{name}({z}, {n(d)}) - g"])
            self.lines.append(f"{kind} r{k} = {form};")
            self.names.append((f"r{k}", kind))

    # Divisors that are zero on a few inputs

    def over_zeros(self):
        """Divides where a number is not zero and has another number where it is, as every method does that guards a division.
        What a machine finds for such a division anyway must not reach the result."""
        r, kind = self.r, self.r.choice(["int", "long", "long"])
        n = lambda value: literal(value, kind)  # noqa: E731
        a, b = (name if of == kind else f"({kind}) {name}" for name, of in self.names)
        # An input at which most divisors are zero.
        at, to = ((r.randint(*limits) + END[kind]) % (2 * END[kind]) - END[kind] for limits in self.ranges)
        # Most often what the input leaves is a function of its position in a cycle that another division asks for.
        k, c, e = r.choice([(4, 3, 1461), (4, 3, 1461), (400, 591, 146097), (5, 2, 153), (12, 5, 367), (7, 3, 1000)])
        d, few = r.choice([e, e, e, r.choice(SMALL + LARGE)]), r.choice([7, 255, 4095])
        self.lines.append(f"{kind} p = Math.floorMod({a}, {n(d)});")
        divisors = [f"p - {n(at % d)}"] * 3 + ["p", b, f"{b} - {n(to)}", f"{a} - {n(at)}", f"({a} & {n(few)}) - {n(at & few)}", f"p / {n(r.choice(SMALL))}"]
        if r.random() < .7:
            self.lines.append(f"{kind} y = Math.floorDiv({n(k)} * ({a}) + {n(c)}, {n(e)});")
            divisors += [f"y - {n((k * at + c) // e)}", f"y % {n(r.choice(SMALL))}"]
        words = [a, "p", "p", n(r.choice(SMALL + LARGE))]
        for k in range(r.randint(1, 3)):
            z, way, name = r.choice(divisors), r.choice(["by", "by", "left", "caught"]), f"r{k}"
            x = r.choice(words)
            x = r.choice([x, f"-{x}", f"-({n(r.choice(SMALL))} * {x} + {n(r.choice(LARGE))})", f"{x} - {n(r.choice(LARGE))}"])
            rest = way == "left" or way == "caught" and kind == "int"
            other = r.choice([x, x, n(0), n(1), n(-1)] if rest else [n(-1), n(-1), n(1), n(0), x, b])
            self.lines.append(f"{kind} z{k} = {z}, {name} = {way}({x}, z{k}, {other});")
            if r.random() < .6:
                told = f"{name} {r.choice(['==', '==', '==', '<', '>'])} {n(r.randint(-40, 40))}"
                self.lines.append(f"if ({told} && {r.choice([f'({b} & {n(3)}) == {n(r.randrange(4))}', f'{b} * {n(3)} == p', f'{b} > {n(self.ranges[1][0])}'])}) return {r.choice([0, 1, 77])};")
            self.lines.append(f"{name} = {r.choice([name, f'{name} ^ {b}', f'{name} * {b}', f'{name} + {b}', f'{b} - {name}', f'{name} < 0 ? -{name} : {name}'])};")
            self.names.append((name, kind))
            words.append(name)
        if r.random() < .6:
            self.lines.append(f"if (z{r.randrange(k + 1)} != 0) return {r.choice([0, 7, 1000])};")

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

    # Objects, exceptions and methods chosen by what an object is

    def over_objects(self):
        r, lines, nodes, arrays, steps = self.r, self.lines, [], [], []
        some = lambda: r.choice(nodes)  # noqa: E731
        number = lambda: self.word("int") if r.random() < .8 else self.c("int", small=True)  # noqa: E731
        made = lambda: f"new {r.choice(['Node', 'Node', 'Far'])}({number()}, {r.choice(nodes + ['null', 'null'])})"  # noqa: E731
        index = lambda n: f"Math.floorMod({self.word('int')}, {n})"  # noqa: E731
        for name in "pqs"[:r.randint(2, 3)]:
            lines.append(f"Node {name} = {f'{self.condition()} ? {some()} : ' if nodes and r.random() < .4 else ''}{made()};")
            nodes.append(name)
        for k in range(r.randint(2, 5)):
            p, q, x, y = some(), some(), number(), number()
            forms = [f"{p}.n = {x};", f"{p}.n += {q}.size();", f"{p}.next = {q};", f"{p}.w = {self.word('long')};", f"if ({self.condition()}) {p} = {q};", f"{p} = {made()};",
                     f"if ({self.condition()}) {p} = {q}.next == null ? {q} : {q}.next;", f"if ({p} instanceof Far) ((Far) {p}).n = {x};", f"if ({p}.next != null) {p}.next.n ^= {x};",
                     f"try {{ {p}.next.n++; }} catch (NullPointerException e) {{ {q}.n--; }}", f"try {{ ((Far) {p}).n -= {x}; }} catch (ClassCastException e) {{ {p}.n = {y}; }}",
                     f"try {{ {p}.n = down({x}); }} catch (Halt e) {{ {q}.n = e.code; }} catch (ArithmeticException e) {{ {p}.n = -9; }} finally {{ {q}.w++; }}",
                     f"try {{ if ({self.condition()}) throw new Halt({x}); {p}.n += {y}; }} catch (RuntimeException e) {{ {q}.n ^= e instanceof Halt ? ((Halt) e).code : 1; }}",
                     f"try {{ {p}.n = under({x}, {y}); }} catch (IllegalStateException e) {{ {q}.n = e.getMessage() == null ? 1 : {x}; }}",
                     f"synchronized ({p}) {{ {p}.n++; }}", f"for (Node at = {p}; at != {q} && at != null; at = at.next) {{ at.n += 3; if (at.next == {p}) break; if (at.next == at) break; }}",
                     f"switch ({x} % 4) {{ case 0: {p}.n = {y}; case 1: {p}.n++; break; case 3: {q}.n -= 2; break; default: {q}.w = 5; }}",
                     f"switch ({x}) {{ case 0: case 7: case -100: {p}.n = 1; break; case 1000: {p}.n = 2; }}"]
            lines.append(r.choice(forms))
            if r.random() < .25:
                lines.append(f"Node[] all{k} = {{{p}, {q}, null}};")
                lines.append(r.choice([f"all{k}[{index(3)}] = {some()};", f"try {{ all{k}[{index(3)}].n = {x}; }} catch (NullPointerException e) {{ {p}.n = 0; }}", f"{p}.next = all{k}[{index(3)}];",
                                       f"try {{ ((Node[]) new Far[2])[{index(3)}] = {q}; }} catch (ArrayStoreException e) {{ {p}.n = 3; }} catch (ArrayIndexOutOfBoundsException e) {{ {p}.n = 4; }}"]))
                arrays.append(f"all{k}")
            if r.random() < .25:
                lines += [f"int c{k} = {x};", f"Step g{k} = {r.choice(['z -> z * ' + self.c('int') + f' + c{k}', f'z -> z - c{k}', 'Arithmetic::what', 'Math::abs'])};"]
                steps.append(f"g{k}")
            if r.random() < .3:
                lines.append(f"int r{k} = {self.of_nodes(nodes, arrays, steps, number)};")
                self.names.append((f"r{k}", "int"))
        for k in range(r.randint(1, 2)):
            lines.append(f"int o{k} = {self.of_nodes(nodes, arrays, steps, number)};")
            self.names.append((f"o{k}", "int"))

    def of_nodes(self, nodes, arrays, steps, number):
        r = self.r
        p, q, x = r.choice(nodes), r.choice(nodes), number()
        forms = [f"{p}.n", f"{p}.size()", f"{p}.total()", f"{p}.total()", f"{p} == {q} ? 1 : 0", f"{p}.equals({q}) ? 1 : 0", f"{p}.hashCode()", f"(int) {p}.w", f"{p} instanceof Far ? ((Far) {p}).both() : 2",
                 f"{p}.next == {q} ? 3 : 4", f"what({p}.next)", f"what({self.condition()} ? {p} : (Object) Integer.valueOf({x}))", f"{p}.next == null ? {x} : {p}.next.n"]
        if arrays:
            v = r.choice(arrays)
            forms += [f"{v}[Math.floorMod({x}, 3)] == {p} ? 5 : 6", f"what({v}[Math.floorMod({x}, 3)])"] * 2
        if steps:
            forms += [f"{r.choice(steps)}.go({x})", f"{r.choice(steps)}.twice({x})"] * 2
        return r.choice(forms)

    # Text

    def over_strings(self):
        r, lines, texts = self.r, self.lines, []
        some = lambda: r.choice(texts)  # noqa: E731
        whole = lambda: self.word("int")  # noqa: E731
        index = lambda t, more=0: f"Math.floorMod({whole()}, {t}.length(){f' + {more}' if more else ''})"  # noqa: E731
        char = lambda: r.choice(["'1'", "'0'", "'-'", "'x'", f"(char) ('0' + Math.floorMod({whole()}, 10))"])  # noqa: E731
        short = lambda: r.choice(['"1"', '"23"', '":"', '"0"', '"-"', '""', '"n1"'])  # noqa: E731
        for name in "tuv"[:r.randint(1, 3)]:
            x, y = whole(), whole()
            forms = [f'"n" + {x}', f'{x} + ":" + {y}', f"String.valueOf({x})", f"Long.toString({self.word('long')})", f'({self.condition()} ? "" : "10") + {x}', f'" " + {char()} + {x} + " "',
                     f"new StringBuilder().append({x}).append('-').append({self.word('long')}).toString()", f'"a" + ({self.condition()} ? "true" : null) + {x}', f"cut({x}, {y})"]
            if texts:
                forms += [f"{some()} + {some()}", f"{some()}.concat({some()})", f"{self.condition()} ? {some()} : {some()}"]
            lines.append(f"String {name} = {r.choice(forms)};")
            texts.append(name)
        for k in range(r.randint(0, 3)):
            t, u = some(), some()
            lines.append(r.choice([
                f"{t} = {u}.substring({index(u, 1)});", f"{t} = {u}.substring(0, {index(u, 1)});", f"{t} = {u} + {char()};", f"{t} += {whole()};", f"{t} = {u}.replace({short()[:-1].rstrip('n')[:2]}\", {short()});",
                f"if ({t}.length() > 3) {t} = {t}.substring(1, 3);", f"if ({t}.equals({u})) {t} = \"same\";", f"{t} = {u}.trim();", f"{t} = {u}.toLowerCase();",
                f"try {{ {t} = {u}.substring({whole()} % 6, 4); }} catch (StringIndexOutOfBoundsException e) {{ {t} = \"short\"; }}"]))
        for k in range(r.randint(1, 3)):
            t, u = some(), some()
            lines.append(f"int o{k} = " + r.choice([
                f"{t}.length()", f"{t}.hashCode()", f"{t}.equals({u}) ? 1 : 0", f"{t}.indexOf({char()})", f"{t}.indexOf({short()})", f"{t}.lastIndexOf({char()})", f"{t}.compareTo({u})", f"{t}.startsWith({short()}) ? 1 : 0",
                f"{t}.endsWith({u}) ? 1 : 0", f"{t}.contains({short()}) ? 1 : 0", f"{t}.isEmpty() ? 1 : 0", f"{t}.isEmpty() ? -1 : {t}.charAt({index(t)})", f"{t}.isEmpty() ? -1 : {t}.toCharArray()[{index(t)}]",
                f"read({t})", f"read({t})", f"named({t})", f"{t} == {u} ? 1 : 0"]) + ";")
            self.names.append((f"o{k}", "int"))

    # Collections, enums, nested arrays and recursion

    def over_collections(self):
        r, lines = self.r, self.lines
        whole = lambda: self.word("int")  # noqa: E731
        key = lambda: r.choice([f"{whole()} % {r.choice([2, 3, 5, 17, 40])}", f"{whole()} % 5", str(r.choice([0, 1, 2, 3, 16, 17, 33]))])  # noqa: E731
        value = lambda: r.choice([whole(), f"{whole()} % 7", str(r.choice([0, 1, 5, 127, 128, 1000]))])  # noqa: E731
        maps, lists, sets, grids, colors = ["m"], ["l"], [], [], []
        lines += [f"Map<Integer, Integer> m = new {r.choice(['HashMap', 'HashMap', 'LinkedHashMap'])}<>();", "List<Integer> l = new ArrayList<>();"]
        if r.random() < .5:
            lines.append(f"Map<Integer, Integer> n = {r.choice(['new HashMap<>()', 'new LinkedHashMap<>()', 'm'])};")
            maps.append("n")
        if r.random() < .4:
            lines.append("Set<Integer> s = new HashSet<>();")
            sets.append("s")
        if r.random() < .3:
            lines.append(r.choice([f"int[][] g = new int[{r.randint(2, 3)}][3];", f"int[][] g = {{{{1, 2, {whole()}}}, {{{whole()}, 4, 5}}}};"]))
            grids.append("g")
        if r.random() < .3:
            lines.append(r.choice([f"Color c = Color.values()[Math.floorMod({whole()}, 4)];", f"Color c = {self.condition()} ? Color.RED : Color.BLUE;"]))
            colors.append("c")
        for k in range(r.randint(3, 7)):
            m, n, v = r.choice(maps), r.choice(maps), r.choice(lists)
            at, row = f"Math.floorMod({whole()}, {v}.size())", lambda: f"g[Math.floorMod({whole()}, 2)]"  # noqa: E731
            forms = [f"{m}.put({key()}, {value()});"] * 5 + [f"{v}.add({value()});"] * 4 + [
                f"{m}.remove({key()});", f"{m}.putIfAbsent({key()}, {value()});", f"{m}.merge({key()}, {value()}, Integer::sum);", f"{m}.computeIfAbsent({key()}, z -> z + 1);", f"{m}.putAll({n});" if m != n else f"{m}.put(1, 1);",
                f"{m}.computeIfPresent({key()}, (y, z) -> z > {r.choice([0, 3, 100])} ? null : z + y);", f"if ({self.condition()}) {m}.clear();", f"if ({m}.containsKey({key()})) {v}.add({m}.size());", f"{m} = new HashMap<>(); {m}.putAll({n});" if m != n else f"{m} = new LinkedHashMap<>();",
                f"if ({self.condition()}) {v}.add({value()});", f"{v}.add(0, {value()});", f"if (!{v}.isEmpty()) {v}.set({at}, {value()});", f"if (!{v}.isEmpty()) {v}.remove({at});", f"{v}.remove(Integer.valueOf({key()}));",
                f"try {{ {v}.add({v}.get({whole()} % 4)); }} catch (IndexOutOfBoundsException e) {{ {v}.add(-1); }}", f"for (Iterator<Integer> i = {v}.iterator(); i.hasNext();) if (i.next() % 2 == 0) i.remove();",
                f"try {{ for (int x : {v}) if (x == {key()}) {v}.add(1); }} catch (ConcurrentModificationException e) {{ {v}.clear(); }}", f"{v}.addAll({m}.keySet());"]
            forms += [form for s in sets for form in [f"s.add({key()});"] * 4 + [f"s.remove({key()});", f"if (!s.add({key()})) {v}.add(3);", f"s.addAll({v});"]]
            forms += [form for g in grids for form in [f"{row()}[Math.floorMod({whole()}, 3)] = {value()};"] * 3 + [f"{row()} = {row()};", f"{row()}[2]++;", f"{row()} = {row()}.clone();"]]
            forms += [form for c in colors for form in ["c = c.next();", "if (c == Color.GREEN) c = Color.valueOf(\"RED\");", f"if (c.compareTo(Color.BLUE) < 0) {v}.add(c.weight);"]]
            lines.append(r.choice(forms))
        for k in range(r.randint(2, 3)):
            m, n, v = r.choice(maps), r.choice(maps), r.choice(lists)
            forms = [f"or({m}.get({key()}), -5)", f"or({m}.get({key()}), 9)", f"{m}.size()", f"{m}.getOrDefault({key()}, 8)", f"{m}.containsKey({key()}) ? 1 : 0", f"total({m})", f"total({m})", f"total({m}.keySet())", f"{m}.equals({n}) ? 1 : 0",
                     f"{v}.size()", f"{v}.contains({value()}) ? 1 : 0", f"{v}.indexOf({value()})", f"total({v})", f"total({v})", f"{v}.isEmpty() ? 6 : {v}.get({v}.size() - 1)", f"calls(Math.floorMod({whole()}, 7))", f"sum({whole()}, 2, {key()})",
                     f"Optional.ofNullable({m}.get({key()})).map(z -> z + 1).orElse(4)", f"{v}.equals({r.choice(lists)}) ? 1 : 0"]
            forms += [form for s in sets for form in ("s.size()", f"s.contains({key()}) ? 1 : 0", "total(s)")] * 2
            forms += [form for g in grids for form in ("sum(g[0]) - g[1][2]", f"g[Math.floorMod({whole()}, 2)][Math.floorMod({whole()}, 3)]", "g[0] == g[1] ? 1 : 0")] * 2
            forms += [form for c in colors for form in ("part(c)", "c.weight * 3 + c.name().length()", "c.ordinal()")] * 2
            lines.append(f"int o{k} = {r.choice(forms)};")
            self.names.append((f"o{k}", "int"))

    # Arrays and Strings that the method is given

    def give(self):
        """Makes the first input an array or a String. The JVM counts through all of them, so its range is that of their numbers."""
        r, of = self.r, self.r.choice(("int", "int", "String", "String") + CELLS)
        end = {"byte": 2**7, "short": 2**15, "char": 2**16, "boolean": 2, "String": 2**16}.get(of, END.get(of))
        width, longest = (2, 5) if of == "boolean" else r.choice([(2, 5), (3, 4), (5, 3), (9, 2)])
        low = {"boolean": 0, "String": r.choice([48, 97, 65, 0xd7ff, 31])}.get(of, r.choice([0, 0, 1, 97, end - width] + ([] if of == "char" else [-1, -2, -end])))
        self.given = of, low, width, longest
        self.ranges[0] = 0, sum(width ** n for n in range(longest + 1)) - 1

    def over_inputs(self):
        r, lines, of = self.r, self.lines, self.given[0]
        text, flags, wide = of == "String", of == "boolean", "long" if of == "long" else "int"
        long, first = "v.length()" if text else "v.length", "v.charAt({})" if text else "v[{}]"
        at = lambda: r.choice(["0", f"{long} - 1", f"Math.floorMod({self.word('int')}, {long})"])  # noqa: E731
        read = lambda i: first.format(i) + (" ? 1 : 0" if flags else "")  # noqa: E731
        cell = lambda: self.condition() if flags else self.word(wide) if of == wide else f"({of}) ({self.word(wide)})"  # noqa: E731
        empty = f"if ({long} == 0) return {r.choice([0, 7, -1])};"
        lines += [empty] if r.random() < .8 else [f"try {{ {'char' if text else of} no = {first.format(0)}; }} catch ({'StringIndexOutOfBoundsException' if text else 'ArrayIndexOutOfBoundsException'} e) {{ return -3; }}"]
        for k in range(r.randint(0, 3)):
            if text:
                lines.append(r.choice([f"v = v + v.charAt({at()});", f"v = v.substring({at()});", f"if (v.charAt({at()}) == v.charAt({at()})) v = v.substring(0, 1);", f"if (v.compareTo(\"b0\") > 0) v = \"b\" + v;",
                                       f"v = {self.word('int')} + v;", "v = v.toLowerCase();", f"StringBuilder all{k} = new StringBuilder(v); all{k}.append('b').append(v); all{k}.setCharAt({at()}, 'z'); v = all{k}.toString();"]))
            else:
                own = [f"v[{at()}] ^= {cell()};", f"for (int i = 1; i < v.length; i++) v[i] &= v[i - 1];"] if flags else [
                    f"v[{at()}]++;", f"v[{at()}] += {self.word(wide)};", f"for (int i = 1; i < v.length; i++) v[i] += v[i - 1];",
                    f"for (int i = 1; i < v.length; i++) if (v[i - 1] > v[i]) {{ {of} t = v[i]; v[i] = v[i - 1]; v[i - 1] = t; }}"]
                lines.append(r.choice(own + [
                    f"v[{at()}] = {cell()};", f"v[{at()}] = v[{at()}];", f"if ({self.condition()}) v[{at()}] = {cell()};", f"System.arraycopy(v, 0, v, {long} - 1, 1);", f"System.arraycopy(v, 1, v, 0, v.length - 1);",
                    f"v = Arrays.copyOf(v, v.length + {r.choice([0, 1, 2])});", "v = v.clone();", f"v = Arrays.copyOfRange(v, {at()}, v.length);" if of in ("byte", "char") else "v[0]--;" if not flags else "v[0] = !v[0];", f"{of}[] w{k} = v; w{k}[{at()}] = {cell()};", f"Arrays.fill(v, {at()}, v.length, {cell()});",
                    f"{of}[] w{k} = new {of}[v.length]; for (int i = 0; i < v.length; i++) w{k}[v.length - 1 - i] = v[i]; if (Arrays.equals(v, w{k})) v[0] = {cell()}; else v = w{k};"]))
        for k in range(r.randint(1, 3)):
            forms = [(wide, read(at())), (wide, read(at())), ("int", long)]
            if text:
                forms += [("int", form) for form in ("v.hashCode()", f"v.indexOf('{r.choice('ab01A')}')", "v.isEmpty() ? 1 : 0", 'v.equals("ab") ? 1 : 0', "read(v)", "read(v)", f"v.charAt({at()}) - v.charAt({at()})", "v.trim().length()",
                                                     "Character.isLetter(v.charAt(0)) ? 1 : 0", 'v.compareTo("a0")', "largest(v.toCharArray())", "v.lastIndexOf(v.charAt(0))", "runs(v)")]
            else:
                forms += [("int", "Arrays.hashCode(v)"), ("long", "sum(v)"), ("long", "sum(v)")] + ([] if flags else [(wide, f"v[{at()}] - v[{at()}]")]) + ([("int", "largest(v)"), ("int", "found(v, 1)")] if of in ("int", "char") else [])
            kind, value = r.choice(forms)
            lines.append(f"{kind} o{k} = {value};")
            self.names.append((f"o{k}", kind))

    # Loops

    def over_loops(self):
        r, lines = self.r, self.lines
        for k in range(r.randint(1, 2)):
            kind = r.choice(["int", "int", "long"])
            n, s = lambda value: literal(value, kind), f"s{k}"  # noqa: E731,B023
            start, step, m = r.choice([0, 0, 1, 5, -3]), r.choice([1, 1, 1, 2, 3, 7]), r.choice([2, 3, 5, 7, 10, 16, 100, 1000])
            lines.append(f"{kind} {s} = {r.choice([n(0), n(1), self.word(kind)])};")
            body = r.choice([
                f"{s} += i;", f"{s} += {n(r.choice(SMALL))};", f"{s} = ({s} * {n(r.choice(SMALL))} + i) % {n(m)};", f"{s} = Math.floorMod({s} + i, {n(m)});", f"if (i % {m} == 0) {s}++;", f"{s} ^= i;",
                f"if (i == {self.word('int')}) {s} = -1;", f"if (i == {r.choice(SMALL + LARGE)}) {s} = {n(r.choice(SMALL))};", f"{s} |= i & {n(r.choice([1, 6, 8, 15]))};", f"{s} = {s} > {n(m)} ? 0 : {s} + 1;",
                f"if ({s} < {n(m * 10)}) {s} += 2; else {s} -= {n(m)};", f"{s} = Math.max({s}, i % {m});", f"{s} = Math.min({s}, i - {m});", f"if (i > {r.choice(SMALL + LARGE)}) break; {s} = i;", f"if (i % 2 == 0) continue; {s} += 2;",
                f"{s} = -{s};", f"{s} = {n(m)} - {s};", f"for (int j = 0; j < i % 4; j++) {s}++;", f"if ({s} == {n(m)}) return {s}{' > 0 ? 1 : 0' if kind == 'long' else ''};"])
            bound = f"{self.word('int')} % {r.choice([30, 200, 1000])}" if r.random() < .7 else str(r.choice([7, 50, 100, 1000, 3000]))
            lines.append(r.choice([
                f"for (int i = {start}; i < {bound}; i += {step}) {{ {body} }}", f"for (int i = {start}; i < {bound}; i += {step}) {{ {body} }}", f"for (int i = {bound}; i > {start}; i -= {step}) {{ {body} }}",
                f"{{ int i = {self.word('int')}; while (i != 0) {{ i /= {r.choice([2, 3, 10])}; {body} }} }}", f"{{ int i = {start}; do {{ i += {step}; {body} }} while (i <= {bound}); }}"]))
            self.names.append((s, kind))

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

    def all(self):
        """What up to four of the lines have found, together."""
        r, n = self.r, lambda value: literal(value, self.kind)
        names = [name for name, _ in self.names if name not in ("a", "b")]
        return " + ".join(f"({self.kind}) {name} * {n(r.choice([1, 1, 3, 31, 100, 1000]))}" for name in r.sample(names, min(len(names), r.randint(2, 4))))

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

    def over_whole(self):
        """Units and cycles of a number that may have an offset, often one near an end of the range, and sums that no long can hold."""
        r, kind = self.r, self.r.choice(["int", "long", "long", "long"])
        n, end, some = lambda value: literal(value, kind), END[kind], lambda: r.choice(SMALL + LARGE)  # noqa: E731
        far = lambda: r.choice([-1, 1]) * r.choice([end - r.choice([0, 1, 7, 1000]), end // some(), r.getrandbits(r.randint(1, end.bit_length() - 1)), some()])  # noqa: E731
        a, b = (name if of == kind else f"({kind}) {name}" for name, of in self.names)
        unit, d, small, down = some(), some(), some(), r.random() < .7
        over = lambda x, y: f"Math.floorDiv({x}, {n(y)})" if down else f"{x} / {n(y)}"  # noqa: E731
        left = lambda x, y: r.choice([f"Math.floorMod({x}, {n(y)})" if down else f"{x} % {n(y)}", f"{x} - {over(x, y)} * {n(y)}"])  # noqa: E731
        z = a + r.choice(["", "", f" + {n(some())}", f" + {n(far())}"])
        if r.random() < .4:
            z = f"{a} * {n(r.choice([1, -1, 2, unit, far()]))} + {b} * {n(r.choice([0, 1, -1, unit, far()]))} + {n(r.choice([0, far()]))}"
        self.lines += [f"{kind} z = {z};", f"{kind} y = {over('z', unit)};", f"{kind} q = {left(r.choice('yyyz'), d)};",
                       f"{kind} m = {r.choice([over('q', small), left('q', small), over('y', d), 'z - y'])} + {n(r.choice([0, 0, far()]))};"]
        self.names += [(name, kind) for name in "zyqm"]
        if r.random() < .5:
            # The sum of four products of the least long with any other needs more than 128 bits.
            box = {"int": "Integer", "long": "Long"}[kind]
            words = [a, b, f"{a} * {b}", f"({a} & {b})", f"{box}.reverse({a})", f"{box}.reverseBytes({b})", "y"]
            factor, by = r.choice([-end, -end, end // 2, far()]), r.choice([r.choice([2, 4, 8, 64]), some()])
            self.lines.append(f"{kind} w = ({' + '.join(r.sample(words, r.choice([1, 2, 3, 4, 4, 4, 5])))}) * {n(factor)} {r.choice('//%')} {n(by)};")
            self.names.append(("w", kind))
        if r.random() < .3:
            self.lines.append(f"int s = {r.choice(['z', 'y', 'm', a])} {r.choice(['<', '<=', '==', '!='])} {r.choice(['m', 'q', b, 'z + ' + n(far())])} ? 1 : 0;")
            self.names.append(("s", "int"))

    def over_years(self):
        """What a count up to one year and up to another near it are apart, which is small and depends on what the year leaves."""
        r, kind = self.r, self.r.choice(["int", "long", "long"])
        n = lambda value: literal(value, kind)  # noqa: E731
        x = self.names[0][0] if self.kinds[0] == kind else f"({kind}) a"
        by = r.choice([(4, 100, 400), (4, 100, 400), (4, 100, 400), (4, 128, 500), (5, 7, 35), (3, 9, 27), (7, 28, 84), (6, 100, 400), (8, 1000, 3000), (1000, 60000, 1000000007)])
        down, times, near = r.random() < .5, r.choice([0, 1, 12, 364, 365, 365]), r.choice([0, 0, 1, -1, -3, self.constant(kind)])
        first = r.choice([[0, 0, 0], [-1, -1, -1], [d - 1 for d in by], [self.off(r.choice([0, 1, d - 1])) for d in by]])
        # Rounded toward zero, both are the same where the year is not above zero.
        second = [c - d + 1 for c, d in zip(first, by)] if r.random() < .6 else [self.off(c) for c in first]
        one = lambda y, moved: f"{y} * {n(times)} + " + "{} - {} + {}".format(  # noqa: E731
            *(f"Math.floorDiv({y} + {n(c)}, {n(d)})" if down else f"({y} + {n(c)}) / {n(d)}" for c, d in zip(moved, by)))
        count = (lambda y: f"({y} {sign} {n(near)} ? {one(y, first)} : {one(y, second)})") if (sign := r.choice([">=", ">", "", ""])) else (lambda y: one(y, first))
        self.lines += [f"{kind} y = {x}{r.choice(['', '', ' + b', ' - b']) if self.kinds[1] == kind else ''}, z = y + {n(r.choice([1, 1, 1, -1, 2, by[0], by[2]]))};",
                       f"{kind} m = {count('y')};", f"{kind} l = {count('z')} - m;"]
        self.names.append(("l", kind))
        if r.random() < .6:
            leap = f"(y & {n(by[0] - 1)}) == 0" if by[0] in (4, 8) and r.random() < .5 else f"y % {n(by[0])} == 0"
            self.lines.append(f"int leap = {leap} && (y % {n(self.off(by[1]))} != 0 || y % {n(by[2])} == 0) ? 1 : 0;")
            self.names.append(("leap", "int"))
        if r.random() < .4:
            days, size = r.choice([(365, 146097), (1, 400), (1461, 1461), (86400, 604800), (100003, 146097)]), r.random()
            self.lines.append(f"long w = (long) a * {days[0]}L + b; int c = (int) Math.floorDiv(w, {days[1]}L), p = (int) (w - {'(long) ' if size < .2 else ''}c * {days[1]});")
            self.names.append(("p", "int"))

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

    # A second version

    def edited(self, r):
        """Another version of the method: its text with one small edit. The JVM says whether that makes a difference."""
        text, words = self.lines + [self.result], self.profile == "strings" or bool(self.given) and self.given[0] == "String"
        while True:
            new, kind = list(text), r.choices(["number", "operator", "input", "order", "result", "faster"], [20, 20, 15, 10, 15, 20])[0]
            i = r.randrange(len(new))
            fixed = "while" in new[i] or "switch" in new[i]
            if kind == "number" and not fixed:
                spots = [m for m in re.finditer(r"""(?<![\w.'"])(?<![-+/*]= )\d+(?=L?(?![\w.'"]))""", new[i])]
                if spots:
                    m = r.choice(spots)
                    n, end = int(m[0]), END["long" if new[i][m.end():].startswith("L") else "int"]
                    other = r.choice([n - 1, n + 1, n + 1, r.choice(SMALL)])
                    # The cells of an array of a narrow type have no room for more than they hold.
                    if 0 <= other < (n if re.match(r"(byte|short|char)\[\] \w+ = {", new[i]) else end):
                        new[i] = new[i][:m.start()] + str(other) + new[i][m.end():]
            elif kind == "operator" and not fixed:
                other = {"+": "-", "-": "+", "*": "+", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "/": "%", "%": "/", "==": "!=", "&": "|", "|": "^", "^": "|", ">>": ">>>", ">>>": ">>"}
                spots = [m for m in re.finditer(r"(?<= )(\+|-|\*|<=?|>=?|/|%|==|&|\||\^|>>>?)(?= )", new[i]) if not (words and i < len(new) - 1 and m[0] == "+")]
                if spots:
                    m = r.choice(spots)
                    new[i] = new[i][:m.start()] + other[m[0]] + new[i][m.end():]
            elif kind == "input":
                size = "v.length() == 1" if words and self.given else "v.length == 1" if self.given else f"a == {literal(r.randint(*self.ranges[0]), self.kinds[0])}"
                new.insert(0, f"if ({size} && b == {literal(r.randint(*self.ranges[1]), self.kinds[1])}) return {r.choice([0, 1, 7, -3])};")
            elif kind == "order" and i < len(new) - 2:
                # A line may declare several numbers.
                made = re.match(r"[\w<>\[\], ]+ \w+ = ", new[i]) and re.findall(r"\b(\w+) = ", new[i])
                if made and "return" not in new[i] + new[i + 1] and not any(re.search(rf"\b{name}\b", new[i + 1]) for name in made):
                    new[i], new[i + 1] = new[i + 1], new[i]
            elif kind == "result":
                x, one = f"({self.kind}) {r.choice(self.names)[0]}", new[-1]
                new[-1] = r.choice([f"({one}) * 1", f"-(-({one}))", f"~~({one})", f"(({one}) ^ 5) ^ 5", f"({one}) + 0", f"({one}) + {x} - {x}", f"{x} - ({x} - ({one}))", "done"])
                if new[-1] == "done":
                    new.insert(len(new) - 1, f"{self.kind} done = {one};")
            elif kind == "faster":
                spots = [m for m in re.finditer(r"(\((?:int|long)\) [a-z]\w*|(?<![\w.)])[a-z]\w*) ([*/%]) (\d+)(L?)(?![\w.])", new[i]) if int(m[3])]
                if spots:
                    m = r.choice(spots)
                    x, n, many = m[1], int(m[3]), m[3] + m[4]
                    bits, less = n.bit_length() - 1, str(n - 1) + m[4]
                    whole = n == 1 << bits
                    new[i] = new[i][:m.start()] + {
                        "*": f"({x} << {bits})" if whole else f"({x} * {less} + {x})", "/": f"({x} >> {bits})" if whole else f"(({x} - {x} % {many}) / {many})",
                        "%": f"({x} & {less})" if whole else f"({x} - {x} / {many} * {many})"}[m[2]] + new[i][m.end():]
            if new != text:
                other = copy.copy(self)
                other.lines, other.result = new[:-1], new[-1]
                return other

    # What is written out

    def source(self):
        (k, l), body = self.kinds, "".join(f"        {line}\n" for line in self.lines)
        first = {None: f"{k} a", "String": "String v"}.get(self.given and self.given[0], f"{self.given and self.given[0]}[] v")
        return f"{self.helper}    static {self.kind} f{self.number}({first}, {l} b) {{\n{body}        return {self.result};\n    }}\n"

    def trial(self, classes=("Arithmetic",)):
        (k, l), ends = self.kinds, ", ".join(literal(n, "long") for limits in self.ranges for n in limits)
        if self.inputs:
            at = ", ".join(literal(n, "long") for pair in self.inputs for n in pair)
            return f"        all.add(pool.submit(() -> at({self.number}, (a, b) -> {classes[0]}.f{self.number}(({k}) a, ({l}) b), {at})));\n"
        first = f"{self.given[0]}Of(cells(a, {literal(self.given[1], 'long')}, {self.given[2]}))" if self.given else f"({k}) a"
        calls = ", ".join(f"(a, b) -> {name}.f{self.number}({first}, ({l}) b)" for name in classes)
        return f"        all.add(pool.submit(() -> {'compared' if len(classes) > 1 else 'tried'}({self.number}, {ends}, {calls})));\n"

    def guard(self):
        limits = [f"{name} >= {literal(low, kind)} && {name} <= {literal(high, kind)}" for name, kind, (low, high) in zip("ab", self.kinds, self.ranges)]
        if self.given:
            of, low, width, longest = self.given
            size, cell, n = ("v.length()", "v.charAt({})", str) if of == "String" else ("v.length", "v[{}]", lambda value: literal(value, "long" if of == "long" else "int"))
            limits[0] = " && ".join([f"{size} <= {longest}"] + [f"({size} <= {i} || {cell.format(i)} >= {n(low)} && {cell.format(i)} <= {n(low + width - 1)})" for i in range(longest) if of != "boolean"])
        return " && ".join(limits)


def methods(profile, seed, count):
    r = random.Random(f"{profile} {seed}")
    return [Method(i, profile, r) for i in range(count)]


def claims(method, said):
    """The claims about a method for which the JVM gave these numbers, and whether each is true."""
    n = lambda value: literal(value, method.kind)  # noqa: E731
    if method.inputs:
        at = [" || ".join(f"{name} != {literal(value, kind)}" for name, kind, value in zip("ab", method.kinds, pair)) for pair in method.inputs]
        return [claim for where, result in zip(at, map(int, said.split())) for claim in
                [("another result there", f"{where} || result != {n(result)}", False), ("its result there", f"{where} || result == {n(result)}", True)]]
    rare, _, absent, least, greatest, *ends = map(int, said.split())
    found = [("never its rarest", f"result != {n(rare)}", False),
             ("between its ends", f"result >= {n(least)} && result <= {n(greatest)}", True)]
    if -END[method.kind] <= absent < END[method.kind] and absent > rare:
        found.append(("never an absent one", f"result != {n(absent)}", True))
    if least < greatest:
        found.append(("below its greatest", f"result < {n(greatest)}", False))
    if method.profile == "loops" and ends:
        # An invariant knows one end of the range, or the last bits.
        found += [("at least its least", f"result >= {n(least)}", True), ("at most its greatest", f"result <= {n(greatest)}", True)]
        rarest = min((times, bits) for bits, times in enumerate(ends) if times)[1]
        found.append(("never its rarest last bits", f"(result & 7) != {rarest}", False))
        found += [("never absent last bits", f"(result & 7) != {bits}", True) for bits, times in enumerate(ends) if not times][:1]
    return found


def contradicts(verdict, true):
    """Whether an answer is wrong. An open one is not."""
    return verdict in DECIDED and (verdict == "verified") != true


def unconfirmed(problem):
    """Whether the interpreter does not confirm what the checker found. Past a loop that an invariant closes this is expected."""
    return "does not reproduce" in str(problem) and "goes past a loop" not in str(problem)


def written(chosen):
    """The class of these methods, and one that they use."""
    head, rest = {"zeros": (HELPERS + ZEROS, ""), "library": ("import java.nio.*;\n\n" + HELPERS + LIBRARY, TABLES), "divisors": ("import java.nio.*;\n\n" + HELPERS + LIBRARY, TABLES), "arrays": ("import java.util.Arrays;\n\n" + HELPERS + ARRAYS, ""),
                  "objects": (HELPERS + OBJECTS, ""), "strings": (HELPERS + TEXT, ""), "collections": ("import java.util.*;\n\n" + HELPERS + COLLECTIONS, ""),
                  "inputs": ("import java.util.Arrays;\n\n" + HELPERS + ARRAYS + TEXT + INPUTS, "")}.get(chosen[0].profile, (HELPERS, ""))
    return head + "\n".join(m.source() for m in chosen) + "}\n", rest


def compiled(java, classes, sources):
    classes.mkdir(parents=True)
    for name, text in sources.items():
        (classes / f"{name}.java").write_text(text)
    subprocess.run([java / "javac", "-proc:none", "-parameters", "-g", "-d", classes, *(classes / f"{name}.java" for name in sources)], check=True)


def run_tried(java, classes, threads):
    run = subprocess.run([java / "java", "-Xmx1500m", "-XX:+UseSerialGC", "-XX:-StackTraceInThrowable", "-cp", classes, "Tried", str(threads)], check=True, capture_output=True, text=True)
    return run.stdout.splitlines()


def tried(chosen, java, folder, threads):
    """What the JVM says of each method: numbers about its results, or that one of its inputs throws."""
    text, rest = written(chosen)
    compiled(java, folder / "classes", {"Arithmetic": text + rest, "Tried": TRIED % (len(chosen), "".join(m.trial() for m in chosen))})
    return run_tried(java, folder / "classes", threads)


def compared(chosen, others, java, folder, threads):
    """On how many inputs the JVM sees each method differ from its second version, and on which first."""
    (before, rest), (after, _) = written(chosen), written(others)
    public = lambda text: re.sub(r"(?m)^    static (\w+ f\d+\()", r"    public static \1", text)  # noqa: E731
    compiled(java, folder / "before", {"Arithmetic": public(before) + rest})
    compiled(java, folder / "after", {"Arithmetic": public(after) + rest})
    named = lambda text, name: re.sub(r"\bArithmetic\b", name, text)  # noqa: E731
    compiled(java, folder / "classes", {"Before": named(before, "Before") + rest, "After": named(after, "After"),
                                        "Tried": TRIED % (len(chosen), "".join(m.trial(("Before", "After")) for m in chosen))})
    return run_tried(java, folder / "classes", threads)


def ask(checker, home, folder, method, claim, seconds, unwind):
    """The checker's answer to a claim about a method, or without one to whether its two versions agree."""
    what = (["prove", f"Arithmetic#f{method.number}", "--classes", folder / "classes", "--allow-non-public", "--assert", claim] if claim else
            ["equivalence", "--target", f"Arithmetic#f{method.number}", "--before", folder / "before", "--after", folder / "after"])
    command = [checker, *what, "--assume", method.guard(), "--engine", "native", "--gaps", "strict", "--unwind", str(unwind or UNWIND.get(method.profile, 128)), "--timeout", str(seconds), "--json"]
    # The checker runs the bytecode of the JDK that it finds, and that has to be the one it is compared with.
    run = subprocess.run([str(part) for part in command], capture_output=True, text=True, env={**os.environ, "JAVA_HOME": str(home)})
    try:
        answer = json.loads(run.stdout)
    except ValueError:
        return {"verdict": "no answer", "problem": (run.stdout + run.stderr)[-500:]}
    return answer[0] if isinstance(answer, list) else answer


def compare(checker, home, profile, seed, count, seconds, jobs, pairs=False, unwind=None):
    """One seed's methods, as a row of counts and the answers that are wrong."""
    chosen, wrong = methods(profile, seed, count), []
    answers, rules, reasons = collections.Counter(), collections.Counter(), collections.Counter()
    with tempfile.TemporaryDirectory(prefix="arithmetic-") as work, ThreadPoolExecutor(jobs) as pool:
        folder = Path(work)
        if pairs:
            others = [m.edited(random.Random(f"{profile} {seed} {m.number}")) for m in chosen]
            said = compared(chosen, others, Path(home) / "bin", folder, min(jobs, 4))
            asked = [(m, line, "the same" if line == "0" else "different", None, line == "0") for m, line in zip(chosen, said)]
        else:
            said = tried(chosen, Path(home) / "bin", folder, min(jobs, 4))
            asked = [(m, line, *claim) for m, line in zip(chosen, said) if line != LEFT_OUT for claim in claims(m, line)]
        began = time.monotonic()
        given = pool.map(lambda question: ask(checker, home, folder, question[0], question[3], seconds, unwind), asked)
        for (m, line, name, claim, true), answer in zip(asked, given):
            verdict, native = answer.get("verdict"), (answer.get("search") or {}).get("native") or {}
            answers[f"{name}: {verdict}"] += 1
            rules.update(rule for rule in RULES if native.get(rule))
            if verdict in DECIDED and native.get("loops"):
                rules["decided past a loop"] += 1
            if verdict not in DECIDED:
                reasons[re.sub(r"\d+", "N", str(answer.get("problem")))[:200]] += 1
            if contradicts(verdict, true) or verdict == "no answer" or unconfirmed(answer.get("problem")):
                inputs = [i.get("value") for i in (answer.get("counterexample") or {}).get("inputs", [])]
                wrong.append({"profile": profile, "seed": seed, "method": m.source(), "guard": m.guard(), "claim": claim, "true": true,
                              "answer": verdict, "inputs": inputs, "jvm": line, "problem": answer.get("problem"), **({"second": others[m.number].source()} if pairs else {})})
    return {"profile": f"{profile} pairs" if pairs else profile, "seed": seed, "methods": len(chosen), "leftOut": said.count(LEFT_OUT), "questions": len(asked),
            "seconds": round(time.monotonic() - began, 1), "answers": dict(sorted(answers.items())), "rules": dict(sorted(rules.items())),
            "open": dict(reasons.most_common())}, wrong


def seeds(text):
    first, _, last = text.partition("-")
    return range(int(first), int(last or first) + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checker", type=Path, default=os.environ.get("JVMCONTRACT"), help="the jvmcontract binary (default: $JVMCONTRACT)")
    parser.add_argument("--profile", choices=PROFILES, action="append", help="may be repeated (default: all)")
    parser.add_argument("--pairs", action="store_true", help="compare two versions of each method")
    parser.add_argument("--unwind", type=int, metavar="N", help="how often the checker goes round a loop itself (default: 128, and 6 for the profile loops)")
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
    if args.pairs and "whole" in (args.profile or []):
        parser.error("the profile whole has no pairs: a few inputs do not show that two versions agree")
    rows, wrong, reasons = [], [], collections.Counter()
    for profile in args.profile or [name for name in PROFILES if not (args.pairs and name == "whole")]:
        for seed in args.seeds:
            row, found = compare(args.checker, home, profile, seed, args.methods, args.seconds, args.jobs, args.pairs, args.unwind)
            rows.append(row)
            wrong += found
            reasons.update(row["open"])
            decided = sum(n for name, n in row["answers"].items() if name.endswith(DECIDED))
            print(f"{row['profile']:11} seed {seed}: {row['methods']} methods, {row['questions']} claims, {decided} decided, {len(found)} wrong, {row['seconds']} s", flush=True)
    for reason, times in reasons.most_common(5):
        print(f"open {times:6}: {reason}")
    for one in wrong:
        print(f"\n{'WRONG' if one['answer'] in DECIDED else 'NOT CONFIRMED'}: {one['answer']} for a {'true' if one['true'] else 'false'} claim\n{one['method']}{one.get('second', '')}    {one['guard']}\n    {one['claim'] or 'both agree'}")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        with open(args.checker, "rb") as binary:
            digest = hashlib.file_digest(binary, "sha256").hexdigest()
        release = (Path(home) / "release").read_text().splitlines()
        settings = {name: value for name, value in os.environ.items() if name.startswith("JVMCONTRACT_") and name != "JVMCONTRACT_LIB_TREE"}
        summary = {"checker": digest, "settings": settings, "java": next((line for line in release if line.startswith("JAVA_RUNTIME_VERSION")), None),
                   "seconds": args.seconds, "unwind": args.unwind, "jobs": args.jobs, "rows": rows, "wrong": wrong}
        (args.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
