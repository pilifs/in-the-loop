package arrayops;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class Cells {
    private static final VarHandle CELL = MethodHandles.arrayElementVarHandle(Object[].class);

    private static final class Marker { }
    private static final class Other { }

    private static int id(Object value, Marker a, Marker b) {
        return value == null ? 0 : value == a ? 1 : value == b ? 2 : 3;
    }

    public static int observe(int code) {
        Marker a = new Marker();
        Marker b = new Marker();
        Object[] first = {null, a};
        Object[] other = {b, null};
        switch (code) {
            case 0: {
                boolean installed = CELL.compareAndSet(first, 0, null, a);
                return (installed ? 10 : 0) + id(first[0], a, b);
            }
            case 1: {
                boolean installed = CELL.compareAndSet(first, 1, b, null);
                return (installed ? 10 : 0) + id(first[1], a, b);
            }
            case 2: {
                Object previous = CELL.getAndSet(first, 0, b);
                return 10 * id(previous, a, b) + id(first[0], a, b);
            }
            case 3: {
                Marker previous = (Marker) CELL.getAndSet(first, 1, b);
                return 10 * id(previous, a, b) + id(first[1], a, b);
            }
            case 4: {
                Object[] selected = other;
                Object previous = CELL.getAndSet(selected, 0, a);
                return 100 * id(previous, a, b) + 10 * id(first[0], a, b) + id(other[0], a, b);
            }
            case 5:
                return 10 * id((Object) CELL.getVolatile(first, 0), a, b)
                        + id((Marker) CELL.getVolatile(first, 1), a, b);
            case 6:
                try {
                    return id((Object) CELL.getVolatile((Object[]) null, 0), a, b);
                } catch (NullPointerException expected) {
                    return 30 + id(first[1], a, b);
                }
            case 7:
            case 8:
                try {
                    return CELL.compareAndSet(first, code == 7 ? -1 : 2, null, a) ? 10 : 0;
                } catch (ArrayIndexOutOfBoundsException expected) {
                    return 40 + id(first[1], a, b);
                }
            case 9:
                try {
                    Other previous = (Other) CELL.getAndSet(first, 1, b);
                    return id(previous, a, b);
                } catch (ClassCastException expected) {
                    return 50 + id(first[1], a, b);
                }
            default:
                try {
                    Object previous = CELL.getAndSet(first, code - 11, b);
                    return 100 + 10 * id(previous, a, b) + id(first[0], a, b);
                } catch (ArrayIndexOutOfBoundsException expected) {
                    return 150 + id(first[1], a, b);
                }
        }
    }

    public static boolean weakControl(int index) {
        Object[] values = new Object[2];
        return CELL.weakCompareAndSet(values, index, null, new Marker());
    }
}
