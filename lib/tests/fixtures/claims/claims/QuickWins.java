package claims;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Iterator;

public final class QuickWins {
    public static final class Nested {}

    static class TrackedList extends ArrayList<String> {
        int changes;

        TrackedList(int initialCapacity) {
            super(initialCapacity);
        }

        @Override
        public boolean add(String value) {
            changes++;
            return super.add(value);
        }

        @Override
        public void add(int index, String value) {
            changes++;
            super.add(index, value);
        }
    }

    static final class ShadowingList extends ArrayList<String> {
        int size = 42;

        ShadowingList(int cap) {
            super(cap);
        }

        int ownSize() {
            return size;
        }
    }

    public static boolean arrayListSubclass(boolean insertAtFront) {
        TrackedList list = new TrackedList(2);
        list.add("a");
        if (insertAtFront) {
            list.add(0, "b");
        } else {
            list.add("b");
        }
        Iterator<String> it = list.iterator();
        String first = it.next();
        String second = it.next();
        boolean expectedOrder = insertAtFront
                ? "b".equals(first) && "a".equals(second)
                : "a".equals(first) && "b".equals(second);
        ShadowingList shadow = new ShadowingList(1);
        shadow.add("x");
        return list.changes == 2 && list.size() == 2 && !it.hasNext() && expectedOrder
                && shadow.size() == 1 && shadow.ownSize() == 42;
    }

    public static boolean arrayListSubclassNegativeCapacity() {
        try {
            new TrackedList(-1);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    public static boolean wrongSubclassList(boolean insertAtFront) {
        TrackedList list = new TrackedList(1);
        list.add("a");
        if (insertAtFront) {
            list.add(0, "b");
        }
        return "a".equals(list.get(0));
    }

    public static boolean canonicalTopLevel() {
        Class<?> own = QuickWins.class;
        Class<?> jdk = String.class;
        return own.getCanonicalName() == own.getName()
                && "claims.QuickWins".equals(own.getCanonicalName())
                && jdk.getCanonicalName() == jdk.getName()
                && "java.lang.String".equals(jdk.getCanonicalName());
    }

    public static boolean canonicalNested() {
        return "claims.QuickWins.Nested".equals(Nested.class.getCanonicalName());
    }

    public static boolean canonicalArray() {
        return "java.lang.String[]".equals(String[].class.getCanonicalName());
    }

    public static boolean durationMillis(int millis) {
        if (millis < -2500 || millis > 2500) return true;
        Duration d = Duration.ofMillis(millis);
        Duration copy = Duration.ofMillis(millis);
        if (!d.equals(copy) || d.compareTo(copy) != 0 || d.toMillis() != millis) return false;
        if (millis == 0) return d == Duration.ZERO && d.isZero() && !d.isNegative();
        if (millis < 0) return d.isNegative() && !d.isZero();
        return !d.isNegative() && !d.isZero();
    }

    public static boolean durationConcrete() {
        Duration keepAlive = Duration.ofMillis(1200);
        Duration neg = Duration.ofMillis(-500);
        return keepAlive.getSeconds() == 1L && keepAlive.getNano() == 200_000_000
                && neg.getSeconds() == -1L && neg.getNano() == 500_000_000
                && keepAlive.equals(Duration.ofSeconds(1, 200_000_000))
                && Duration.ofMillis(0) == Duration.ZERO;
    }

    public static boolean wrongDuration(int millis) {
        if (millis < -100 || millis > 100) return true;
        return !Duration.ofMillis(millis).isNegative();
    }

    public static void main(String[] args) {
        if (!arrayListSubclass(false) || !arrayListSubclass(true)
                || !arrayListSubclassNegativeCapacity()
                || !wrongSubclassList(false) || wrongSubclassList(true)
                || !canonicalTopLevel() || !canonicalNested() || !canonicalArray()
                || !durationConcrete() || !durationMillis(0) || !durationMillis(1200) || !durationMillis(-500)
                || !wrongDuration(0) || wrongDuration(-1)) {
            throw new AssertionError();
        }
    }
}
