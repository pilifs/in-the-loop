package lo;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.util.Arrays;
import java.util.Comparator;

/**
 * Loops that put other objects in the place of their own, move numbers together, or use a class for the first time. Each
 * claim of Broken is false on a JVM, and only once a late iteration has done what the ones before did not. Its twin in Kept
 * is the same loop without that step, and holds. A claim throws an AssertionError where it fails.
 */
public final class H {
    private H() {}

    static final class Box {
        int v;
        int w;
        Box next;
    }

    static class Animal {}

    static final class Cat extends Animal {}

    static final class Dog extends Animal {}

    static int seen;
    static int zero;
    static Object registry;
    static int[] shelf;

    /** Its initializer reads nothing that a program can change. */
    static final class Quiet {
        static final int[] TABLE = {1, 2, 3};
        static final Box FIRST = new Box();
    }

    /** Its value is what another class held when it was first used. */
    static final class Reads {
        static final int AT = seen;
    }

    /** The same, through a call. */
    static final class ReadsFar {
        static final int[] AT = {before()};

        static int before() {
            return seen + 1;
        }
    }

    /** Its initializer says that it ran. */
    static final class Registers {
        static {
            registry = new Object();
        }

        static int same(int n) {
            return n;
        }
    }

    /** Its initializer writes into an array that was there before it. */
    static final class Scribbles {
        static {
            shelf[0] = 1;
        }

        static int same(int n) {
            return n;
        }
    }

    /** Its initializer fails. */
    static final class Fails {
        static final int NEVER = 1 / zero;
    }

    static void check(boolean holds) {
        if (!holds) {
            throw new AssertionError();
        }
    }

    static boolean out(int n, int k) {
        return n < 0 || n > 1000 || k < 0;
    }

    /** Claims that hold. */
    public static final class Kept {
        private Kept() {}

        /** Room that grows by pieces: what is written next stands in the last one. */
        public static void pieces(int n, int k) {
            if (out(n, k)) return;
            int start = 0;
            int room = 1;
            int count = 0;
            for (int i = 0; i < n; i++) {
                if (count - start == room) {
                    start += room;
                    room <<= 1;
                }
                check(count - start < room);
                count++;
            }
        }

        /** A window that moves with a position and a mark in it, and a position that goes back to the mark. */
        public static void window(int n, int k) {
            if (out(n, k)) return;
            int start = 0;
            int at = 0;
            int marked = 0;
            for (int i = 0; i < n; i++) {
                int what = i & 3;
                if (what == 0) {
                    if (at - start < 4) {
                        at++;
                    }
                } else if (what == 1) {
                    marked = at;
                } else if (what == 2) {
                    at = marked;
                } else {
                    start += 5;
                    at += 5;
                    marked += 5;
                }
            }
            check(at - start <= 4 && at >= start);
        }

        /** A buffer that is replaced by a longer one when it is full. */
        public static void grows(int n, int k) {
            if (out(n, k)) return;
            byte[] buffer = new byte[1];
            int count = 0;
            for (int i = 0; i < n; i++) {
                if (count == buffer.length) {
                    buffer = new byte[count + 4];
                }
                buffer[count++] = 1;
            }
            check(count <= buffer.length);
        }

        /** Two arrays, one of them replaced again and again: they are never the same. */
        public static void apart(int n, int k) {
            if (out(n, k)) return;
            int[] first = new int[1];
            int[] now = new int[1];
            for (int i = 0; i < n; i++) {
                now = new int[1];
            }
            check(first != now);
        }

        /** An object replaced by one of the same class and content. */
        public static void renewed(int n, int k) {
            if (out(n, k)) return;
            Box box = new Box();
            for (int i = 0; i < n; i++) {
                box = new Box();
            }
            check(box.v == 0 && box.next == null);
        }

        /** An array replaced by one as long with the same cells. */
        public static void recopied(int n, int k) {
            if (out(n, k)) return;
            int[] cells = {4, 2};
            for (int i = 0; i < n; i++) {
                cells = new int[] {4, 2};
            }
            check(cells.length == 2 && cells[1] == 2);
        }

        /** Two names for whichever of two new arrays an iteration chose. */
        public static void together(int n, int k) {
            if (out(n, k)) return;
            int[] one = new int[1];
            int[] two = one;
            for (int i = 0; i < n; i++) {
                one = i == k ? new int[1] : new int[2];
                two = one;
            }
            check(one == two);
        }

        /** A box made at the first round, and counted in from then on. */
        public static void lazy(int n, int k) {
            if (out(n, k)) return;
            Box box = null;
            for (int i = 0; i < n; i++) {
                if (box == null) {
                    box = new Box();
                } else {
                    box.v++;
                }
            }
            check(box == null || box.v < n);
        }

        /** A number set again and again to what it was. */
        public static void restored(int n, int k) {
            if (out(n, k)) return;
            int at = k;
            for (int i = 0; i < n; i++) {
                at = k + i;
                at -= i;
            }
            check(at == k);
        }

        /** A rest that gets smaller by what a start moves on. */
        public static void moved(int n, int k) {
            if (out(n, k)) return;
            int start = 0;
            int rest = k;
            for (int i = 0; i < n; i++) {
                int step = i & 3;
                start += step;
                rest -= step;
            }
            check(start + rest == k);
        }

        /** The start is put where the position is, which stays. They are one number, and their sum is what it was. */
        public static void trailed(int n, int k) {
            if (out(n, k)) return;
            Box box = new Box();
            for (int i = 0; i < n; i++) {
                box.w = box.v;
            }
            check(box.w == box.v);
        }

        /** A sum of ones and twos. */
        public static void summed(int n, int k) {
            if (out(n, k)) return;
            int sum = 0;
            for (int i = 0; i < n; i++) {
                sum += i == k ? 2 : 1;
            }
            check(sum <= 2 * n);
        }

        /** A mark that is where the reading began until it is set. */
        public static void marked(int n, int k) {
            if (out(n, k)) return;
            int at = 0;
            int mark = 0;
            boolean set = false;
            for (int i = 0; i < n; i++) {
                if (i == k) {
                    mark = at;
                    set = true;
                }
                at++;
            }
            check(set || mark == 0);
        }

        /** A position that goes back to its mark, and never before it. */
        public static void reset(int n, int k) {
            if (out(n, k)) return;
            int at = 0;
            int mark = 0;
            for (int i = 0; i < n; i++) {
                if ((i & k) == 1) {
                    at = mark;
                } else if ((i & k) == 2) {
                    mark = at;
                } else {
                    at++;
                }
            }
            check(at >= mark);
        }

        /** A class first used in the loop, whose table is always the same. */
        public static void quiet(int n, int k) {
            if (out(n, k)) return;
            int last = -1;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    last = Quiet.TABLE[2] + Quiet.FIRST.v;
                }
            }
            check(last >= -1 && last <= 255);
        }

        /** What a read gives is a byte, or -1 at the end. */
        public static void peeked(int n, int k) {
            if (out(n, k)) return;
            byte[] bytes = {7, -7, 0, 127};
            int next = -1;
            for (int i = 0; i < n; i++) {
                next = i < k ? bytes[i & 3] & 0xFF : -1;
            }
            check(next >= -1 && next < 256);
        }

        /** What a class read of a number that nothing changes. */
        public static void readsConstant(int n, int k) {
            if (out(n, k)) return;
            int got = 0;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    got = Reads.AT;
                }
            }
            check(got == 0);
        }
    }

    /** Claims that a late iteration breaks. */
    public static final class Broken {
        private Broken() {}

        /** The last piece is one shorter late. */
        public static void pieces(int n, int k) {
            if (out(n, k)) return;
            int start = 0;
            int room = 1;
            int count = 0;
            for (int i = 0; i < n; i++) {
                if (count - start == room) {
                    start += room;
                    room <<= 1;
                }
                check(count - start < room);
                count++;
                if (i == 6) {
                    room--;
                }
            }
        }

        /** The mark leaves the window late, and the position follows it. */
        public static void window(int n, int k) {
            if (out(n, k)) return;
            int start = 0;
            int at = 0;
            int marked = 0;
            for (int i = 0; i < n; i++) {
                int what = i & 3;
                if (what == 0) {
                    if (at - start < 4) {
                        at++;
                    }
                } else if (what == 1) {
                    marked = at;
                    if (i == 9) {
                        marked += 9;
                    }
                } else if (what == 2) {
                    at = marked;
                } else {
                    start += 5;
                    at += 5;
                    marked += 5;
                }
            }
            check(at - start <= 4 && at >= start);
        }

        /** The buffer is replaced by a short one late. */
        public static void grows(int n, int k) {
            if (out(n, k)) return;
            byte[] buffer = new byte[1];
            int count = 0;
            for (int i = 0; i < n; i++) {
                if (count == buffer.length) {
                    buffer = new byte[count + 4];
                }
                buffer[count++] = 1;
                if (i == 6) {
                    buffer = new byte[1];
                }
            }
            check(count <= buffer.length);
        }

        /** One array under two names until one of them names another, just like it. */
        public static void parted(int n, int k) {
            if (out(n, k)) return;
            int[] first = new int[1];
            int[] now = first;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    now = new int[1];
                }
            }
            check(first == now);
        }

        /** The other name is an array's cell. */
        public static void partedFromCell(int n, int k) {
            if (out(n, k)) return;
            Box now = new Box();
            Box[] held = {now};
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    now = new Box();
                }
            }
            check(held[0] == now);
        }

        /** The other name is a field. */
        public static void partedFromField(int n, int k) {
            if (out(n, k)) return;
            Box holder = new Box();
            Box now = new Box();
            holder.next = now;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    now = new Box();
                }
            }
            check(holder.next == now);
        }

        /** The other name is a static field. */
        public static void partedFromStatic(int n, int k) {
            if (out(n, k)) return;
            int[] now = new int[1];
            shelf = now;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    now = new int[1];
                }
            }
            check(shelf == now);
        }

        static int[] kept(int[] given, int n) {
            int[] now = given;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    now = new int[1];
                }
            }
            return now;
        }

        /** The other name is a local of the method that called. */
        public static void partedFromCaller(int n, int k) {
            if (out(n, k)) return;
            int[] first = new int[1];
            check(kept(first, n) == first);
        }

        /** The other name is the JVM's own, for a literal. */
        public static void partedFromLiteral(int n, int k) {
            if (out(n, k)) return;
            Object now = "literal";
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    now = new String("literal");
                }
            }
            check(now == "literal");
        }

        /** The object is replaced by one of another class. */
        public static void otherClass(int n, int k) {
            if (out(n, k)) return;
            Animal animal = new Cat();
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    animal = new Dog();
                }
            }
            check(animal instanceof Cat);
        }

        /** The object is replaced by one with another number in it. */
        public static void renewed(int n, int k) {
            if (out(n, k)) return;
            Box box = new Box();
            for (int i = 0; i < n; i++) {
                box = new Box();
                if (i == 6) {
                    box.w = 1;
                }
            }
            check(box.w == 0);
        }

        /** The object is replaced by one that holds something. */
        public static void filled(int n, int k) {
            if (out(n, k)) return;
            Box box = new Box();
            for (int i = 0; i < n; i++) {
                box = new Box();
                if (i == 6) {
                    box.next = new Box();
                }
            }
            check(box.next == null);
        }

        /** The array is replaced by a longer one. */
        public static void longer(int n, int k) {
            if (out(n, k)) return;
            int[] cells = new int[2];
            for (int i = 0; i < n; i++) {
                cells = new int[i == 6 ? 3 : 2];
            }
            check(cells.length == 2);
        }

        /** The array is replaced by one with another number in it. */
        public static void recopied(int n, int k) {
            if (out(n, k)) return;
            int[] cells = {4, 2};
            for (int i = 0; i < n; i++) {
                cells = new int[] {4, i == 6 ? 3 : 2};
            }
            check(cells[1] == 2);
        }

        /** What is wrong is in a cell that the arrays before did not have. */
        public static void pastTheEnd(int n, int k) {
            if (out(n, k)) return;
            int[] cells = {0, 0};
            for (int i = 0; i < n; i++) {
                cells = i == 6 ? new int[] {0, 0, 5} : new int[] {0, 0};
            }
            int third = 0;
            try {
                third = cells[2];
            } catch (ArrayIndexOutOfBoundsException e) {
                // There is none.
            }
            check(third == 0);
        }

        /** The same, in an array of more cells than are followed one by one. */
        public static void pastTheMost(int n, int k) {
            if (out(n, k)) return;
            int[] cells = {0, 0};
            for (int i = 0; i < n; i++) {
                cells = i == 6 ? new int[12] : new int[2];
                if (cells.length > 11) {
                    cells[11] = 5;
                }
            }
            check(cells.length < 12 || cells[11] == 0);
        }

        /** Whichever of two arrays an iteration chose, one of them known by another name. */
        public static void chosen(int n, int k) {
            if (out(n, k)) return;
            int[] one = new int[1];
            int[] two = new int[1];
            int[] now = one;
            for (int i = 0; i < n; i++) {
                now = i == k ? two : one;
            }
            two[0] = 5;
            check(now[0] == 0);
        }

        /** Which of the two it was. */
        public static void chosenWhich(int n, int k) {
            if (out(n, k)) return;
            int[] one = new int[1];
            int[] two = new int[1];
            int[] now = two;
            for (int i = 0; i < n; i++) {
                now = i < 6 || i == k ? two : one;
            }
            check(now == two);
        }

        /** What is in the one that was chosen, of two that are not as long. */
        public static void chosenCells(int n, int k) {
            if (out(n, k)) return;
            int[] now = {0};
            for (int i = 0; i < n; i++) {
                now = i == 6 ? new int[] {1, 0} : new int[] {0};
            }
            check(now[0] == 0);
        }

        /** The same, chosen the other way round. */
        public static void chosenCellsTurned(int n, int k) {
            if (out(n, k)) return;
            int[] now = {0};
            for (int i = 0; i < n; i++) {
                now = i != 6 ? new int[] {0} : new int[] {1, 0};
            }
            check(now[0] == 0);
        }

        /** A number that is five before the loop, for one input among many. */
        public static void rare(int n, int k) {
            if (out(n, k)) return;
            int last = 5 * (((k ^ 11) - 1) >>> 31);
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    last = 1;
                }
            }
            check(last <= 1);
        }

        /** Two names for what an iteration chose, until one of them names something else. */
        public static void together(int n, int k) {
            if (out(n, k)) return;
            int[] one = new int[1];
            int[] two = one;
            for (int i = 0; i < n; i++) {
                one = i == k ? new int[1] : new int[2];
                two = one;
                if (i == 6) {
                    two = new int[one.length];
                }
            }
            check(one == two);
        }

        /** Nothing where there was an array. */
        public static void dropped(int n, int k) {
            if (out(n, k)) return;
            int[] now = new int[1];
            for (int i = 0; i < n; i++) {
                now = i == 6 ? null : new int[1];
            }
            check(now != null);
        }

        /** The box is made at the first round, and another flag is set once it has counted to five. */
        public static void lazy(int n, int k) {
            if (out(n, k)) return;
            Box box = null;
            int flag = 0;
            for (int i = 0; i < n; i++) {
                if (box == null) {
                    box = new Box();
                } else if (box.v == 5) {
                    flag = 1;
                } else {
                    box.v++;
                }
            }
            check(flag == 0);
        }

        /** A number that is small while there is no box, and is not when the box goes. */
        public static void left(int n, int k) {
            if (out(n, k)) return;
            Box box = null;
            int last = 0;
            for (int i = 0; i < n; i++) {
                if (box == null) {
                    last = i & 1;
                    if (i == 5) {
                        box = new Box();
                    }
                } else {
                    box = null;
                    last = 7;
                }
            }
            check(last <= 1);
        }

        /** The same of a number that is only written when the box goes. */
        public static void leftOnce(int n, int k) {
            if (out(n, k)) return;
            Box box = null;
            int last = 0;
            for (int i = 0; i < n; i++) {
                if (box == null) {
                    if (i == 5) {
                        box = new Box();
                    }
                } else {
                    box = null;
                    last = 7;
                }
            }
            check(last == 0);
        }

        /** A chain that gets one link longer each time. */
        public static void linked(int n, int k) {
            if (out(n, k)) return;
            Box first = null;
            for (int i = 0; i < n; i++) {
                Box box = new Box();
                box.next = first;
                box.v = first == null ? 0 : first.v + 1;
                first = box;
            }
            check(first == null || first.v != 6);
        }

        /** The number is set to one more, once. */
        public static void restored(int n, int k) {
            if (out(n, k)) return;
            int at = k;
            for (int i = 0; i < n; i++) {
                at = i == 6 ? k + 1 : k;
            }
            check(at == k);
        }

        /** The rest gets smaller by one more, once. */
        public static void moved(int n, int k) {
            if (out(n, k)) return;
            int start = 0;
            int rest = k;
            for (int i = 0; i < n; i++) {
                int step = i & 3;
                start += step;
                rest -= step;
                if (i == 6) {
                    rest--;
                }
            }
            check(start + rest == k);
        }

        /** What was read is more than a byte, once. */
        public static void peeked(int n, int k) {
            if (out(n, k)) return;
            byte[] bytes = {7, -7, 0, 127};
            int next = -1;
            for (int i = 0; i < n; i++) {
                next = i < k ? bytes[i & 3] & 0xFF : i == 6 ? 256 : -1;
            }
            check(next >= -1 && next < 256);
        }

        /** A late round leaves the loop by a return. */
        public static void returned(int n, int k) {
            if (out(n, k)) return;
            check(first(n) < 0);
        }

        private static int first(int n) {
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    return i;
                }
            }
            return -1;
        }

        /** A late round leaves it by an exception. */
        public static void thrown(int n, int k) {
            if (out(n, k)) return;
            boolean caught = false;
            try {
                for (int i = 0; i < n; i++) {
                    if (i == 6) {
                        throw new IllegalStateException();
                    }
                }
            } catch (IllegalStateException e) {
                caught = true;
            }
            check(!caught);
        }

        /** A late round, of one caller in many, reads a text that the JVM's locale has a part in, which is a gap. */
        public static void unread(int n, int k) {
            if (out(n, k)) return;
            int read = 0;
            for (int i = 0; i < n; i++) {
                if (i == 6 && k == 11 && String.format("%d", k).length() > 0) {
                    read = 1;
                }
            }
            check(read == 0);
        }

        record Pair(int one, int two) {}

        /** A late round, of one caller in many, does what the checker does not do: it calls a method that the JVM writes for a record. */
        public static void unfollowed(int n, int k) {
            if (out(n, k)) return;
            int read = 0;
            for (int i = 0; i < n; i++) {
                if (i == 6 && k == 11 && new Pair(k, i).equals(new Pair(k, i))) {
                    read = 1;
                }
            }
            check(read == 0);
        }

        /** The position moves on once, for one caller in many, after the start was put there. */
        public static void trailed(int n, int k) {
            if (out(n, k)) return;
            Box box = new Box();
            for (int i = 0; i < n; i++) {
                box.w = box.v;
                if (i == 6 && k == 11) {
                    box.v++;
                }
            }
            check(box.w == box.v);
        }

        /** The sum gets a hundred, once. */
        public static void summed(int n, int k) {
            if (out(n, k)) return;
            int sum = 0;
            for (int i = 0; i < n; i++) {
                sum += i == 6 ? 100 : 1;
            }
            check(sum <= 2 * n);
        }

        /** The mark is moved without being set, once. */
        public static void marked(int n, int k) {
            if (out(n, k)) return;
            int at = 0;
            int mark = 0;
            boolean set = false;
            for (int i = 0; i < n; i++) {
                if (i == k) {
                    mark = at;
                    set = true;
                }
                at++;
                if (i == 6) {
                    mark = at;
                }
            }
            check(set || mark == 0);
        }

        /** The mark is set ahead of the position, once. */
        public static void reset(int n, int k) {
            if (out(n, k)) return;
            int at = 0;
            int mark = 0;
            for (int i = 0; i < n; i++) {
                if ((i & k) == 1) {
                    at = mark;
                } else if ((i & k) == 2) {
                    mark = at;
                } else {
                    at++;
                }
                if (i == 6) {
                    mark = at + 1;
                }
            }
            check(at >= mark);
        }

        /** The class reads a number that the loop has changed by then. */
        public static void reads(int n, int k) {
            if (out(n, k)) return;
            int got = 0;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    got = Reads.AT;
                }
                seen++;
            }
            check(got == 0);
        }

        /** The same through a call, into an array of the class's own. */
        public static void readsFar(int n, int k) {
            if (out(n, k)) return;
            int got = 1;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    got = ReadsFar.AT[0];
                }
                seen++;
            }
            check(got == 1);
        }

        /** The class tells another one that it was used. */
        public static void registers(int n, int k) {
            if (out(n, k)) return;
            registry = null;
            int sum = 0;
            for (int i = 0; i < n; i++) {
                sum += i < 6 ? 1 : Registers.same(1);
            }
            check(registry == null);
        }

        /** The class writes into an array it did not make. */
        public static void scribbles(int n, int k) {
            if (out(n, k)) return;
            shelf = new int[1];
            int sum = 0;
            for (int i = 0; i < n; i++) {
                sum += i < 6 ? 1 : Scribbles.same(1);
            }
            check(shelf[0] == 0);
        }

        /** The class cannot be initialized. */
        public static void fails(int n, int k) {
            if (out(n, k)) return;
            int caught = 0;
            for (int i = 0; i < n; i++) {
                if (i == 6) {
                    try {
                        caught += Fails.NEVER;
                    } catch (ExceptionInInitializerError e) {
                        caught = 1;
                    }
                }
            }
            check(caught == 0);
        }
    }

    /** A loop that never ends. What is said after it holds of the runs in which it does: of none. */
    public static final class Endless {
        private Endless() {}

        /** The counter goes up while there is no box, and down while there is one. */
        public static void turns(int n, int k) {
            if (out(n, k)) return;
            Box box = null;
            int limit = n + 1;
            int i = 0;
            while (i <= limit) {
                if (box == null) {
                    i++;
                    if (i > n) {
                        box = new Box();
                    }
                } else {
                    i--;
                    if (i <= 0) {
                        box = null;
                    }
                }
            }
            check(false);
        }
    }

    /** Runs every claim over a few inputs, each in classes nobody has used yet, and prints the first input that breaks it. */
    public static void main(String[] args) throws Exception {
        URL[] here = {H.class.getProtectionDomain().getCodeSource().getLocation()};
        for (String side : new String[] {"Kept", "Broken"}) {
            Method[] claims = Class.forName("lo.H$" + side).getMethods();
            Arrays.sort(claims, Comparator.comparing(Method::getName));
            for (Method claim : claims) {
                if (claim.getDeclaringClass() == Object.class) {
                    continue;
                }
                System.out.println(side + "." + claim.getName() + " " + broken(here, side, claim.getName()));
            }
        }
    }

    private static String broken(URL[] here, String side, String name) throws Exception {
        for (int n : new int[] {0, 1, 2, 3, 6, 7, 9, 17}) {
            for (int k : new int[] {0, 1, 3, 6, 11}) {
                try (URLClassLoader fresh = new URLClassLoader(here, null)) {
                    fresh.loadClass("lo.H$" + side).getMethod(name, int.class, int.class).invoke(null, n, k);
                } catch (InvocationTargetException e) {
                    if (e.getCause().getClass() == AssertionError.class) {
                        return "is broken by n=" + n + " k=" + k;
                    }
                    throw e;
                }
            }
        }
        return "holds";
    }
}
