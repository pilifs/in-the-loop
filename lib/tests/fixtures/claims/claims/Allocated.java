package claims;

import java.util.Arrays;

/** Arrays as large as the input says, which may be more than the checker holds cells for. */
public final class Allocated {
    /** The longest array a JVM makes. Of one more it throws an OutOfMemoryError, however much memory it has. */
    static final int LONGEST = Integer.MAX_VALUE - 2;

    /** A value behind its length, as a decoder reads it: the array is made before the bytes are known to be there. */
    static byte[] read(byte[] from, int size) {
        byte[] to = new byte[size];
        int there = Math.min(size, from.length);
        System.arraycopy(from, 0, to, 0, there);
        if (there < size) throw new IllegalStateException("cut short");
        return to;
    }

    /** The bytes are all there, or the reader says that they are not. */
    public static boolean decoded(byte[] from, int size) {
        try {
            byte[] to = read(from, size);
            if (to.length != size || size > from.length) return false;
            for (int i = 0; i < size; i++) if (to[i] != from[i]) return false;
            return true;
        } catch (IllegalStateException cut) {
            return size > from.length;
        } catch (NegativeArraySizeException none) {
            return size < 0;
        } catch (OutOfMemoryError refused) {
            return size > LONGEST;
        }
    }

    /** An index is inside or outside whatever the cells hold, and so is a range that is copied, filled or taken from. */
    public static boolean ranges(int size, int at, int count) {
        if (size < 0 || size > LONGEST) return true;
        long[] cells = new long[size], few = {1, 2, 3};
        boolean inside = at >= 0 && at < size;
        try {
            cells[at] = 7;
            if (!inside) return false;
        } catch (ArrayIndexOutOfBoundsException outside) {
            if (inside) return false;
        }
        Arrays.fill(cells, 5);
        boolean fits = at >= 0 && count >= 0 && count <= 3 && at <= size - count;
        try {
            System.arraycopy(few, 0, cells, at, count);
            if (!fits) return false;
            System.arraycopy(cells, at, few, 0, count);
            return count == 3 || few[2] == 3;
        } catch (ArrayIndexOutOfBoundsException outside) {
            return !fits;
        }
    }

    /** A copy is as long as it is asked to be, as a buffer that grows is. What it holds is known of a short one. */
    public static boolean copied(byte[] from, int size) {
        try {
            byte[] to = Arrays.copyOf(from, size);
            return to.length == size && (size == 0 || size > 4 || to[0] == (from.length > 0 ? from[0] : 0));
        } catch (NegativeArraySizeException none) {
            return size < 0;
        } catch (OutOfMemoryError refused) {
            return size > LONGEST;
        }
    }

    /** Wrong for the two largest sizes, which no JVM gives an array. */
    public static boolean granted(int size) {
        try {
            return size <= 0 || new int[size].length == size;
        } catch (OutOfMemoryError refused) {
            return false;
        }
    }

    /** A buffer of a fixed size, more than the checker holds cells for. */
    public static boolean fixed(int at) {
        byte[] buffer = new byte[1 << 20];
        try {
            buffer[at] = 1;
            return at >= 0 && at < 1 << 20;
        } catch (ArrayIndexOutOfBoundsException outside) {
            return at < 0 || at >= 1 << 20;
        }
    }

    /** A new array holds zeros. */
    public static boolean zero(int size) {
        if (size <= 0 || size > LONGEST) return true;
        int[] cells = new int[size];
        return cells[size - 1] == 0;
    }

    /** What is written is there to be read. */
    public static boolean kept(int size, char value) {
        if (size <= 0 || size > LONGEST) return true;
        char[] cells = new char[size];
        cells[0] = value;
        return cells[0] == value;
    }

    /** The same after more writes than the checker keeps of a large array. It does not know the first one any more. */
    public static boolean rewritten(int size, char value) {
        if (size < 100 || size > LONGEST) return true;
        char[] cells = new char[size];
        for (int i = 0; i < 70; i++) cells[i] = value;
        return cells[0] == value;
    }

    /** Wrong from a length of 1,000 on, which a run shows. */
    public static boolean small(int size) {
        return size < 0 || new byte[size].length < 1000;
    }

    /** Wrong from 110,000,000 bytes on, more than the interpreter holds, which a JVM shows. */
    public static boolean heavy(int size) {
        return size < 100_000_000 || size > 120_000_000 || new byte[size].length < 110_000_000;
    }

    /** True where the memory is there, 800 MB and more. */
    public static boolean vast(int size) {
        if (size < 100_000_000 || size > 200_000_000) return true;
        try {
            long[] cells = new long[size];
            return cells[size - 1] == 0;
        } catch (OutOfMemoryError refused) {
            return false;
        }
    }

    /** Wrong from 150,000,000 longs on, which is 1.2 GB. A run that has less shows nothing. */
    public static boolean lacking(int size) {
        return size < 100_000_000 || size > 200_000_000 || new long[size].length < 150_000_000;
    }

    public static void main(String[] args) {
        for (int size : new int[] {-1, 0, 1, 2, 3, 8, 9, 100, 5000, LONGEST + 1, Integer.MAX_VALUE})
            for (int at : new int[] {-1, 0, 1, 2, 8, 97, 99, 4999, Integer.MAX_VALUE, Integer.MIN_VALUE})
                for (int count : new int[] {-1, 0, 1, 3, 4, Integer.MAX_VALUE})
                    if (!ranges(size, at, count) || !decoded(new byte[] {1, 2, 3}, size) || !zero(size) || !kept(size, 'x') || !rewritten(size, 'x') || !copied(new byte[] {4, 5}, size) || !copied(new byte[0], size) || !fixed(at))
                        throw new AssertionError(size + " " + at + " " + count);
        if (small(1000) || !small(999) || granted(LONGEST + 1) || granted(Integer.MAX_VALUE) || !granted(5000)) throw new AssertionError();
    }
}
