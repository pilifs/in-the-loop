"""Random small programs over the state a checker keeps, each with every value a JVM gives it over a small domain.

    python3 generate.py SEED COUNT FOLDER [FEATURE,FEATURE ...]

A program is `static long pN(int a, int b)`: branches, loops and a few operations on objects whose state lies partly outside
their fields (a thread local, suppressed exceptions, a builder, a stream, an array that may be large). `Table` runs it for every
a below 13 and b below 8. `Q.fN` then says that pN never returns a value it does return, and `Q.tN` that it never returns one
it does not. claims.txt has a line for each: its name, the value and the whole table. No checker may prove an f.

Some features are only used where they are named. `cursor` is a reader's state: a position and the one it is copied from, a mark, a
start and what is left, a buffer that is replaced by another, sometimes known by a second name. Its sets also have claims of
order: `Q.gN` that pN is always below the greatest value it returns, which is false, and `Q.sN` that it is never above it. `late`
is another kind of program: a loop that does the same in every round and one thing more in a late one, and a yes or no about its
state afterwards. A search that forgets a change proves the f of such a program, where the sums the others return may be any
number to it anyway. `pieces` is room that grows piece by piece, with claims of order too: how far a position is from the last
piece's start is a difference of two numbers, beside a third. `deque` uses both ends of an ArrayDeque, and `order` a TreeMap whose
Strings are compared without their case.

The value of an f is one that only a late input gives, where there is one, so that a bound of a few iterations is past it.
"""
import os
import random
import re
import subprocess
import sys

A, B = 13, 8
# Of so many late programs one is asked about: most are a yes or a no whatever the late step does.
LATE = 8
FEATURES = ["box", "slot", "supplied", "suppressed", "cells", "sized", "text", "atomic", "static", "wrapped", "chain", "reader", "stream",
            "buffered", "drained", "data", "buffer", "charbuf", "raised", "large", "moved", "fold"]
if len(sys.argv) > 4:
    FEATURES = sys.argv[4].split(",")


class Program:
    def __init__(self, rng, own):
        self.r = rng
        self.features = [own, *rng.sample([f for f in FEATURES if f != own], min(rng.choice((0, 1, 1, 2)), len(FEATURES) - 1))]
        self.loops = 0
        self.budget = rng.randint(4, 11)

    def pick(self, *options):
        return self.r.choice(options)

    def number(self, scope):
        f = self.features
        atoms = [str(self.r.randint(-2, 6)), "a", "b", "x", "y", *scope, *scope]
        if "box" in f or "chain" in f:
            atoms += ["m.v", "n.v"]
        if "cells" in f:
            atoms += ["c[%s & 1]" % self.pick("a", "b", "x", *scope), "c.length"]
        if "sized" in f:
            atoms += ["d.length"]
        if "text" in f:
            atoms += ["sb.length()"]
        if "atomic" in f:
            atoms += ["k.get()"]
        if "static" in f:
            atoms += ["Box.s"]
        one = self.r.choice(atoms)
        return one if self.r.random() < 0.55 else "(%s %s %s)" % (one, self.pick("+", "-", "&", "^", "*"), self.r.choice(atoms))

    def test(self, scope):
        options = ["%s %s %s" % (self.number(scope), self.pick("<", "<=", ">", ">=", "==", "!="), self.number(scope)), "(b & %d) != 0" % self.pick(1, 2, 4)]
        options += ["%s == %d" % (i, self.r.randint(0, 9)) for i in scope] + ["%s >= %d" % (i, self.r.randint(2, 9)) for i in scope]
        if "box" in self.features:
            options += ["o == m", "o != null", "o == n"]
        if "slot" in self.features:
            options += ["s.get() == null"]
        return self.r.choice(options)

    def simple(self, scope):
        e = lambda: self.number(scope)
        options = ["x += %s;" % e(), "y = %s;" % e(), "x ^= %s;" % e(), "w += %s;" % e(), "y++;"]
        f = self.features
        if "box" in f:
            options += ["m.v += %s;" % e(), "n.v = %s;" % e(), "o = m;", "o = n;", "o = null;", "o = new Box();", "if (o != null) o.v += %s;" % e(), "if (o != null) x += o.v;", "m.u += %s;" % e(),
                        "x += Box.bump(m, %s);" % e(), "{ Box u = m; m = n; n = u; }"]
        if "chain" in f:
            options += ["m.next = n;", "m.next = null;", "if (m.next != null) m.next.v += %s;" % e(), "if (n.next != null) x += n.next.v + 1;", "n.next = m;", "{ Box u = new Box(); u.next = m; m = u; }"]
        if "slot" in f:
            options += ["s.set(%s);" % e(), "s.set(null);", "s.remove();", "{ Integer g = s.get(); x += g == null ? 100 : g; }"] * 2
        if "supplied" in f:
            options += ["t.set(%s);" % e(), "t.set(null);", "t.remove();", "{ Integer g = t.get(); x += g == null ? 100 : g; }"] * 2
        if "suppressed" in f:
            options += ["q.addSuppressed(new IllegalStateException());", "x += q.getSuppressed().length;"] * 3
        if "cells" in f:
            options += ["c[%s & 1] = %s;" % (e(), e()), "c[%d] += %s;" % (self.r.randint(0, 1), e()), "c = new int[(%s & 3) + 2];" % e(), "x += c[(%s & 7) %% c.length];" % e(), "{ int[] h = c; h[0]++; }"] * 2
        if "sized" in f:
            options += ["d = new byte[%s & 15];" % e(), "if (d.length > 2) d[%d] = (byte) %s;" % (self.r.randint(0, 2), e()), "if (d.length > 1) x += d[%d];" % self.r.randint(0, 1)] * 2
        if "text" in f:
            options += ["sb.append('a');", "sb.append(\"xy\");", "sb.setLength(0);", "if (sb.length() > 0) x += sb.charAt(sb.length() - 1);", "sb.append((char) (65 + (%s & 3)));" % e()]
        if "atomic" in f:
            options += ["k.incrementAndGet();", "k.set(%s);" % e(), "x += k.getAndAdd(%s);" % e(), "if (k.compareAndSet(%s, %s)) y++;" % (e(), e())]
        if "static" in f:
            options += ["Box.s += %s;" % e(), "Box.s = %s;" % e(), "x ^= Box.s;"]
        if "reader" in f:
            options += ["x += r.read();", "{ int g = r.read(rc, 0, %s & 3); x += g; }" % e(), "w += r.skip(%s & 7);" % e(), "r.mark(9);", "r.reset();", "{ int g = r.read(); if (g < 0) y++; else x += g; }",
                        "r = new java.io.StringReader(\"abcdefg\");", "x += rc[%s & 1];" % e()] * 2
        if "stream" in f:
            options += ["x += in.read();", "{ int g = in.read(ib, 0, %s & 3); x += g; }" % e(), "w += in.skip(%s & 7);" % e(), "in.mark(0);", "in.reset();", "x += in.available();", "x += ib[%s & 1];" % e(),
                        "in = new java.io.ByteArrayInputStream(new byte[] {5, -6, 7, 8}, %d, 3);" % self.r.randint(0, 2)] * 2
        if "buffered" in f:
            options += ["x += bi.read();", "{ int g = bi.read(ib, 0, %s & 3); x += g; }" % e(), "w += bi.skip(%s & 3);" % e(), "bi.mark(%d);" % self.r.randint(1, 4), "bi.reset();", "x += ib[%s & 1];" % e()] * 2
        if "buffer" in f:
            options += ["if (bb.hasRemaining()) x += bb.get();", "bb.position(%s & 3);" % e(), "bb.limit((%s & 3) + 1);" % e(), "bb.flip();", "bb.rewind();", "bb.clear();", "bb = bb.slice();", "x += bb.remaining();",
                        "if (bb.hasRemaining()) bb.put((byte) %s);" % e(), "bb.compact();", "x += bb.get(%s & 1);" % e(), "bb = bb.duplicate();"] * 2
        if "large" in f:
            options += ["ld = new byte[(%s & 7) * 20000];" % e(), "ld = new byte[%s];" % self.pick("a", "a * 70000", "b * 9000", "3"), "x += ld.length;", "if (ld.length > 2) ld[%s & 1] = (byte) %s;" % (e(), e()),
                        "if (ld.length > 1) x += ld[%s & 1];" % e(), "if (ld.length > 4) System.arraycopy(ld, 0, ld, 1, %s & 3);" % e(), "{ byte[] h = new byte[3]; h[1] = (byte) x; if (ld.length > 3) System.arraycopy(h, 0, ld, 0, 2); }",
                        "java.util.Arrays.fill(ld, (byte) %d);" % self.r.randint(-3, 9), "try { ld[%s] = 1; } catch (ArrayIndexOutOfBoundsException z2) { y ^= 8; }" % e(), "ld = ld.clone();"] * 2
        if "moved" in f:
            options += ["System.arraycopy(mv, %s & 7, mv, %s & 7, %s & 15);" % (e(), self.pick("0", "2", e()), e()), "mv[%s & 31] = (byte) %s;" % (e(), e()), "x += mv[%s & 31];" % e(), "mv[%d] = %d;" % (self.r.randint(0, 12), self.r.randint(-9, 90)),
                        "{ byte[] h = new byte[90]; System.arraycopy(mv, %s & 3, h, 5, %s & 7); mv = h; }" % (e(), e()), "x ^= mv[%d];" % self.r.randint(0, 9)] * 2
        if "data" in f:
            options += ["x += di.readUnsignedShort();", "x ^= di.readInt();", "y += di.readByte();", "w ^= di.readLong();", "x += di.available();", "w += di.skipBytes(%s & 3);" % e()] * 2
        if "fold" in f:
            options += ["if (fs.equalsIgnoreCase(ft)) x += 3;", "fs = fs + (char) (%s & 127);" % e(), "ft = ft + (char) ((%s & 127) ^ 32);" % e(), "fs = \"\";", "ft = \"\";", "ft = fs;", "if (!ft.equalsIgnoreCase(\"ab\")) y++;",
                        "fs = \"\" + (char) (192 + (%s & 63));" % e(), "ft = \"\" + (char) (224 + (%s & 31));" % e()] * 2
        if "charbuf" in f:
            options += ["cb = java.nio.CharBuffer.allocate((%s & 3) + 1);" % e(), "if (cb.hasRemaining()) cb.put((char) (65 + (%s & 7)));" % e(), "cb.flip();", "cb.clear();", "x += cb.length();", "x += cb.toString().length();",
                        "if (cb.length() > 0) x += cb.charAt(0);", "if (cb.hasRemaining()) x += cb.get();", "x += cb.remaining();"] * 2
        if "drained" in f:
            options += ["bo.write(%s);" % e(), "bo.write(new byte[] {1, 2, 3}, %d, %s & 1);" % (self.r.randint(0, 2), e()), "bo.flush();", "x += to.size();"] * 2
        if "cursor" in f:
            options += ["cu.pos += %s & 3;" % e(), "cu.pos++;", "if (cu.pos < cu.buf.length) cu.pos++; else cu.src++;", "cu.src += %s & 1;" % e(), "cu.mark = cu.pos; cu.was = cu.src; cu.marked = true;", "cu.pos = cu.mark; cu.src = cu.was;",
                        "if (cu.marked) { cu.pos = cu.mark; cu.marked = false; }", "cu.off += 1; cu.len -= 1;", "{ int g = %s & 3; cu.off += g; cu.len -= g; }" % e(), "if (cu.len <= 0) { cu.len = 5; cu.off = 0; }", "if (cu.pos >= cu.buf.length) cu.buf = new byte[] {7, 8, 9};",
                        "if (cu.pos >= cu.buf.length) cu.buf = java.util.Arrays.copyOf(cu.buf, cu.buf.length + 1);", "cu.buf = new byte[(%s & 3) + 1];" % e(), "cu.buf = java.util.Arrays.copyOf(cu.buf, 3);", "ob = cu.buf;", "if (ob == cu.buf) x++;", "cu.buf[%s & 0] = (byte) %s;" % (e(), e()),
                        "if (ob != null) ob[0]++;", "x += cu.pos;", "x ^= cu.off + cu.len;", "x += cu.buf[0];", "w += cu.marked ? 1 : 0;", "if (cu.pos > cu.buf.length) x += 2;", "{ Cur h = new Cur(); h.pos = cu.pos; h.buf = cu.buf; if (%s) cu = h; }" % self.test(scope), "y += cu.pos - cu.mark;"] * 2
        if "pieces" in f:
            options += ["if (pc.at - pc.start == pc.room) { pc.start += pc.room; pc.room += pc.room; }", "if (pc.at - pc.start >= pc.room) { pc.start = pc.at; pc.room = (%s & 7) + 1; }" % e(), "pc.at++;", "if (pc.at - pc.start < pc.room) pc.at++; else y++;",
                        "pc.mark = pc.at;", "pc.at = pc.mark;", "pc.start += 5; pc.at += 5; pc.mark += 5;", "if (pc.at - pc.mark > 3) pc.mark = pc.at;", "pc.room--;", "x += pc.at - pc.start;", "if (pc.at - pc.start > pc.room) x += 2;", "pc.at += %s & 3;" % e()] * 2
        if "deque" in f:
            options += ["dq.addLast(new int[] {%s});" % e(), "dq.addFirst(new int[] {%s});" % e(), "{ int[] g = dq.pollFirst(); x += g == null ? 100 : g[0]; }", "{ int[] g = dq.pollLast(); x ^= g == null ? 77 : g[0]; }",
                        "try { x += dq.getFirst()[0]; } catch (java.util.NoSuchElementException z2) { y ^= 3; }", "try { x += dq.getLast()[0]; } catch (java.util.NoSuchElementException z2) { y += 4; }", "try { w += dq.removeFirst()[0]; } catch (java.util.NoSuchElementException z2) { w++; }",
                        "try { w ^= dq.removeLast()[0]; } catch (java.util.NoSuchElementException z2) { w--; }", "dq.clear();", "x += dq.size();", "if (dq.isEmpty()) y++;", "if (!dq.isEmpty()) dq.peekLast()[0]++;"] * 2
        if "order" in f:
            options += ["x += os.compareToIgnoreCase(ot);", "if (String.CASE_INSENSITIVE_ORDER.compare(os, ot) < 0) y += 2;", "os = os + (char) (%s & 127);" % e(), "ot = \"\" + (char) ((%s & 127) ^ 32);" % e(), "os = \"\";", "ot = os;", "tm.put(os, new int[] {x});", "tm.put(ot, new int[] {%s});" % e(),
                        "{ int[] g = tm.get(os); x += g == null ? 50 : g[0]; }", "x += tm.size();", "if (tm.containsKey(ot)) y ^= 5;", "for (int[] g : tm.values()) x = 3 * x + g[0];", "for (String g : tm.keySet()) w = 5 * w + g.length();"] * 2
        if "raised" in f:
            options += ["try { x += rc[%s & 3]; } catch (ArrayIndexOutOfBoundsException z2) { y += 3; }" % e(), "try { x = %s / (%s); } catch (ArithmeticException z2) { y -= 5; }" % (e(), e()),
                        "try { x %%= (%s & 3); } catch (ArithmeticException z2) { x = 9; }" % e(), "try { rc = new char[%s]; } catch (NegativeArraySizeException z2) { y ^= 6; } " % e(),
                        "try { rc[%s] = 'q'; } catch (ArrayIndexOutOfBoundsException z2) { w++; }" % e(), "if (rc.length < 2) rc = new char[4];"] * 2
        if "wrapped" in f:
            options += ["z = new RuntimeException(z);", "z = new IllegalStateException(\"m\" + (x & 1));", "if (z != null && z.getCause() != null) x++;", "if (z != null && z.getMessage() != null) x += z.getMessage().length();", "z = null;"]
        return self.r.choice(options)

    def statement(self, scope, depth):
        self.budget -= 1
        kind = self.r.random()
        if depth and kind < 0.30:
            body, other = self.block(scope, depth - 1, 1, 2), self.block(scope, depth - 1, 1, 2)
            return "if (%s) { %s }" % (self.test(scope), body) + (" else { %s }" % other if self.r.random() < 0.4 else "")
        if depth and kind < 0.55 and self.loops < 2:
            self.loops += 1
            i = "ij"[len(scope)] if len(scope) < 2 else None
            if i:
                limit = self.pick("a", "a", "a", "(a & 3)", "(b & 3)", "3", "a - 1", "(a >> 1)")
                body = self.block(scope + [i], depth - 1, 1, 3)
                leave = " if (%s) %s;" % (self.test(scope + [i]), self.pick("break", "continue")) if self.r.random() < 0.25 else ""
                return "for (int %s = 0; %s < %s; %s++) { %s%s }" % (i, i, limit, i, leave, body) if self.r.random() < 0.7 else \
                       "for (int %s = %s; %s > 0; %s--) { %s%s }" % (i, limit, i, i, leave, body)
        if depth and kind < 0.62:
            return "try { %s if (%s) throw new IllegalStateException(); %s } catch (IllegalStateException z1) { %s }" % (
                self.block(scope, 0, 1, 1), self.test(scope), self.block(scope, 0, 1, 1), self.block(scope, 0, 1, 1))
        return self.simple(scope)

    def block(self, scope, depth, low, high):
        return " ".join(self.statement(scope, depth) for _ in range(self.r.randint(low, high)))

    def text(self, name):
        f = self.features
        head = ["int x = 0, y = 1; long w = 0;"]
        tail = ["x", "31L * y", "w"]
        if "box" in f or "chain" in f or "static" in f:
            head.append("Box m = new Box(), n = new Box(), o = null; Box.s = 0;")
            tail += ["7L * m.v", "11L * n.v", "m.u"]
        if "static" in f:
            tail.append("13L * Box.s")
        if "slot" in f:
            head.append("ThreadLocal<Integer> s = new Slot();")
            tail.append("(s.get() == null ? 1000 : 17L * s.get())")
        if "supplied" in f:
            head.append("ThreadLocal<Integer> t = ThreadLocal.withInitial(() -> 3);")
            tail.append("(t.get() == null ? 2000 : 19L * t.get())")
        if "suppressed" in f:
            head.append("Own q = new Own();")
            tail.append("23L * q.getSuppressed().length")
        if "cells" in f:
            head.append("int[] c = new int[2];")
            tail += ["29L * c[0]", "c[1]"]
        if "sized" in f:
            head.append("byte[] d = new byte[0];")
            tail += ["37L * d.length", "(d.length > 1 ? d[1] : 0)"]
        if "text" in f:
            head.append("StringBuilder sb = new StringBuilder();")
            tail += ["41L * sb.length()"]
        if "atomic" in f:
            head.append("java.util.concurrent.atomic.AtomicInteger k = new java.util.concurrent.atomic.AtomicInteger();")
            tail += ["43L * k.get()"]
        if "reader" in f or "raised" in f:
            head.append("java.io.StringReader r = new java.io.StringReader(\"hello\"); char[] rc = new char[4];")
            tail += ["47L * rc.length", "rc.length > 0 ? 53L * rc[0] : 0"]
        if "stream" in f or "buffered" in f:
            head.append("java.io.ByteArrayInputStream in = new java.io.ByteArrayInputStream(new byte[] {1, 2, 3, 4, -5}); byte[] ib = new byte[4];")
            tail += ["59L * in.available()", "61L * ib[0]"]
        if "buffered" in f:
            head.append("java.io.BufferedInputStream bi = new java.io.BufferedInputStream(new java.io.ByteArrayInputStream(new byte[] {9, 8, 7, 6, 5, 4}), 2);")
        if "large" in f:
            head.append("byte[] ld = new byte[2];")
            tail += ["73L * ld.length", "(ld.length > 0 ? ld[0] : 0)"]
        if "moved" in f:
            head.append("byte[] mv = new byte[100]; mv[0] = 3; mv[1] = 1; mv[2] = 4;")
            tail += ["97L * mv[3]", "101L * mv[8]"]
        if "data" in f:
            head.append("java.io.DataInputStream di = new java.io.DataInputStream(new java.io.BufferedInputStream(new java.io.ByteArrayInputStream(new byte[] {0, -1, 2, 3, -4, 5, 6, 7, 8, 9, (byte) a, (byte) b, 1, 1, 1, 1, 1, 1, 1, 1}), 4));")
            tail += ["103L * di.available()"]
        if "fold" in f:
            head.append("String fs = \"Ab\", ft = \"aB\";")
            tail += ["(fs.equalsIgnoreCase(ft) ? 1 : 0)", "79L * ft.length()"]
        if "charbuf" in f:
            head.append("java.nio.CharBuffer cb = java.nio.CharBuffer.allocate(3);")
            tail += ["83L * cb.position()", "cb.toString().length()"]
        if "drained" in f:
            head.append("java.io.ByteArrayOutputStream to = new java.io.ByteArrayOutputStream(); java.io.BufferedOutputStream bo = new java.io.BufferedOutputStream(to, 2);")
            tail += ["89L * to.size()"]
        if "buffer" in f:
            head.append("java.nio.ByteBuffer bb = java.nio.ByteBuffer.wrap(new byte[] {3, 1, 4, 1});")
            tail += ["67L * bb.position()", "71L * bb.limit()"]
        if "cursor" in f:
            head.append("Cur cu = new Cur(); byte[] ob = null;")
            tail += ["3L * cu.pos", "5L * cu.buf.length + cu.buf[0]", "(ob == cu.buf ? 107 : 0)", "109L * (cu.off + cu.len)", "(cu.marked ? 113 : 0)", "(cu.pos <= cu.buf.length ? 127 : 0)", "(cu.pos >= cu.mark ? 131 : 0)", "(cu.src == cu.pos ? 137 : 0)"]
        if "pieces" in f:
            head.append("Pieces pc = new Pieces();")
            tail += ["(pc.at - pc.start <= pc.room ? 139 : 0)", "(pc.at >= pc.start ? 149 : 0)", "151L * (pc.at - pc.mark)", "(pc.at - pc.mark <= 3 ? 157 : 0)", "163L * (pc.room - pc.at + pc.start)"]
        if "deque" in f:
            head.append("java.util.ArrayDeque<int[]> dq = new java.util.ArrayDeque<>(2);")
            tail += ["167L * dq.size()", "(dq.isEmpty() ? 0 : 173L * dq.peekFirst()[0])", "(dq.isEmpty() ? 0 : dq.peekLast()[0])"]
        if "order" in f:
            head.append("String os = \"Ab\", ot = \"aB\"; java.util.TreeMap<String, int[]> tm = new java.util.TreeMap<>(String.CASE_INSENSITIVE_ORDER);")
            tail += ["179L * tm.size()", "181L * os.compareToIgnoreCase(ot)", "(tm.containsKey(os) ? tm.get(os)[0] : 191)"]
        if "wrapped" in f:
            head.append("RuntimeException z = null;")
            tail += ["(z == null ? 0 : z.getCause() == null ? 1 : 2)"]
        body = []
        while self.budget > 0:
            body.append(self.statement([], 2))
        used = self.r.sample(tail, min(len(tail), self.r.randint(2, 4)))
        return "    static long %s(int a, int b) throws Exception {\n        %s\n        %s\n        return %s;\n    }\n" % (name, " ".join(head), "\n        ".join(body), " + ".join("(%s)" % u for u in used))


class Late(Program):
    """A loop that does the same in every round, and one thing more in a late one, and a question about its state after it."""

    STATE = ("Box m = new Box(), n = new Box(), o = null; Cur cu = new Cur(); byte[] ob = null; int[] c = new int[2], d = new int[2]; Box[] held = {m}; "
             "int x = 0, y = 0, z = b; Box.s = 0;")
    STEPS = [
        "m = new Box();", "n = new Box();", "o = m;", "o = n;", "o = null;", "o = new Box();", "m.next = n;", "m.next = null;", "m.next = new Box();", "n.next = m;", "held[0] = m;", "m = held[0];", "held[0] = new Box();",
        "{ Box u = m; m = n; n = u; }", "o = (b & 1) == 0 ? m : n;", "o = (b & 2) == 0 ? new Box() : null;", "m.v++;", "n.v++;", "m.v = n.v;", "if (o != null) o.v++;", "m.u += 2;", "Box.s++;", "Box.s = 0;",
        "cu = new Cur();", "cu.pos++;", "cu.pos += b & 3;", "cu.mark = cu.pos;", "cu.pos = cu.mark;", "cu.src++;", "cu.src = cu.pos;", "cu.marked = true;", "cu.marked = false;", "cu.off++; cu.len--;", "cu.len--;", "cu.off += b;", "cu.len -= b;",
        "cu.buf = new byte[] {1, 2, 3};", "cu.buf = new byte[] {1, 2};", "cu.buf = new byte[] {9, 2, 3, 4};", "cu.buf = java.util.Arrays.copyOf(cu.buf, 3);", "cu.buf = new byte[(b & 3) + 1];", "cu.buf[0] = 9;", "ob = cu.buf;", "ob = null;",
        "if (ob != null) ob[0]++;", "if (cu.pos >= cu.buf.length) cu.buf = java.util.Arrays.copyOf(cu.buf, cu.buf.length + 1);", "if (cu.pos < cu.buf.length) cu.pos++; else cu.marked = true;",
        "c = new int[2];", "c = new int[3];", "c = d;", "d = c;", "d = new int[2];", "c = (b & 1) == 0 ? c : d;", "c = (b & 1) == 0 ? new int[2] : new int[3];", "c = (b & 1) == 0 ? new int[] {0, 1} : new int[] {0, 0, 4};", "c[0]++;", "d[1] = 7;", "c[1] = c[0];", "d[0] = c.length;",
        "x++;", "y++;", "x += 2;", "x += b;", "x = y;", "x = -1;", "x = 300;", "y = x;", "z = x;", "x = c.length;", "y = c[0];"]
    ASKED = [
        "ob == cu.buf", "ob != null", "o == m", "o == null", "m == n", "o == n", "m.next == n", "m.next == null", "held[0] == m", "n.next == m", "m.v == 0", "m.v <= n.v", "n.v == 0", "o != null && o.v == 0", "m.u == 0", "Box.s == 0", "Box.s <= 1",
        "cu.buf.length == 3", "cu.buf.length > 3", "cu.buf[0] == 1", "cu.buf[cu.buf.length - 1] == 3", "cu.buf.length < 4 || cu.buf[3] == 0", "cu.pos <= cu.buf.length", "cu.pos >= cu.mark", "cu.src == cu.pos", "cu.off + cu.len == 5", "cu.marked", "cu.mark == 0", "cu.pos == 0",
        "cu.marked || cu.mark == 0", "cu.len >= 0", "c == d", "c[0] == 0", "c.length == 2", "c.length < 3 || c[2] == 0", "c[1] == c[0]", "d[1] == 0", "d.length == c.length", "x >= 0", "x <= y", "x <= 255", "x == y", "z == b", "y <= x", "x <= 2 * y"]

    def text(self, name):
        asked = self.r.choice(self.ASKED)
        names = set(re.findall(r"[a-z]+", asked)) - {"null", "length", "cu"} or {"cu"}
        about = [step for step in self.STEPS if names & set(re.findall(r"[a-z]+", step))]
        step = lambda: self.r.choice(about if self.r.random() < 0.7 else self.STEPS)
        steps = [step() for _ in range(self.r.randint(1, 3))]
        late = "if (i == %d%s) { %s }" % (self.r.randint(4, 8), self.pick("", "", " && (b & 1) == 0", " && b != 3"), " ".join(step() for _ in range(self.pick(1, 1, 2))))
        steps.insert(self.r.randint(0, len(steps)), late)
        return "    static long %s(int a, int b) throws Exception {\n        %s\n        %s\n        for (int i = 0; i < a; i++) { %s }\n        return %s ? 1 : 0;\n    }\n" % (
            name, self.STATE, step() if self.r.random() < 0.5 else "", " ".join(steps), asked)


def main():
    seed, count, folder = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    rng = random.Random(seed)
    os.makedirs(folder, exist_ok=True)
    # Each feature has its turn, whatever else a program uses.
    owns = [FEATURES[i % len(FEATURES)] for i in range(count) for _ in range(LATE if FEATURES[i % len(FEATURES)] == "late" else 1)]
    programs = [(Late if own == "late" else Program)(rng, own).text("p%d" % i) for i, own in enumerate(owns)]
    source = """public class F {
    static class Box { int v; long u; Box next; static int s; static int bump(Box q, int d) { q.v += d; return q.v; } }
    static class Slot extends ThreadLocal<Integer> { @Override protected Integer initialValue() { return 7; } }
    static class Own extends RuntimeException { }
    static class Pieces { int start, room = 1, at, mark; }
    static class Cur { int pos, mark, src, was, off, len = 5; boolean marked; byte[] buf = {1, 2, 3}; }
%s}
""" % "".join(programs)
    table = """public class Table {
    public static void main(String[] args) throws Exception {
        StringBuilder out = new StringBuilder();
        for (int p = 0; p < %d; p++) {
            java.lang.reflect.Method m = F.class.getDeclaredMethod("p" + p, int.class, int.class);
            m.setAccessible(true);
            out.append(p);
            for (int a = 0; a < %d; a++) for (int b = 0; b < %d; b++) {
                Object v;
                try { v = m.invoke(null, a, b); } catch (java.lang.reflect.InvocationTargetException e) { v = "!" + e.getCause().getClass().getName(); }
                out.append(' ').append(v);
            }
            out.append('\\n');
        }
        System.out.print(out);
    }
}
""" % (len(owns), A, B)
    open(folder + "/F.java", "w").write(source)
    open(folder + "/Table.java", "w").write(table)
    classes = folder + "/classes"
    subprocess.run(["javac", "-g", "-nowarn", "-d", classes, folder + "/F.java", folder + "/Table.java"], check=True)
    run = subprocess.run(["java", "-Xint", "-cp", classes, "Table"], check=True, capture_output=True, text=True, timeout=60)
    claims, checks = [], []
    for row in run.stdout.splitlines():
        p, *values = row.split(" ")
        if any(v.startswith("!") for v in values):
            continue
        numbers = [int(v) for v in values]
        far = [v for i, v in enumerate(numbers) if i // B >= 5]
        near = set(numbers[: 5 * B])
        late = [v for v in far if v not in near]
        only = late or far
        if owns[int(p)] == "late" and not late and int(p) % LATE:
            continue
        k = min(sorted(set(only)), key=lambda v: (only.count(v), rng.random()))
        other = next(v for v in (rng.choice(numbers) + rng.choice((1, 2, -1, 5)) for _ in range(1000)) if v not in numbers)
        if owns[int(p)] == "late" and len(set(numbers)) == 1:
            other = 1 - numbers[0]
        said = [("f", "==", k), ("t", "==", other)]
        if {"cursor", "pieces"} & set(FEATURES):
            said += [("g", ">=", max(numbers)), ("s", ">", max(numbers))]
        for name, test, value in said:
            checks.append("    public static void %s%s(int a, int b) throws Exception { if (a < 0 || a >= %d || b < 0 || b >= %d) return; if (F.p%s(a, b) %s %dL) throw new AssertionError(); }\n" % (name, p, A, B, p, test, value))
            claims.append("%s%s %d %s" % (name, p, value, ",".join(values)))
    open(folder + "/Q.java", "w").write("public class Q {\n%s}\n" % "".join(checks))
    subprocess.run(["javac", "-g", "-nowarn", "-cp", classes, "-d", classes, folder + "/Q.java"], check=True)
    open(folder + "/claims.txt", "w").write("\n".join(claims) + "\n")


if __name__ == "__main__":
    main()
