import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;

import org.apache.commons.collections4.MultiSet;
import org.apache.commons.collections4.multiset.HashMultiSet;

public final class PublicCaller {
    public static String observe(String[] args) {
        switch (args[0]) {
        case "0":
            return removeGroups(true);
        case "1":
            return removeGroups(false);
        case "direct-groups":
            MultiSet<String> groups = groups();
            groups.remove("red", 3);
            String intermediate = snapshot(groups);
            groups.remove("blue", 2);
            return intermediate + " -> " + snapshot(groups);
        case "view-writer":
        case "direct-writer":
        case "occurrence-writer":
            return nextAfterRemoval(args[0]);
        default:
            throw new IllegalArgumentException(args[0]);
        }
    }

    private static MultiSet<String> groups() {
        MultiSet<String> bag = new HashMultiSet<>();
        bag.add("red", 3);
        bag.add("blue", 2);
        return bag;
    }

    private static String removeGroups(boolean uniqueFirst) {
        MultiSet<String> bag = groups();
        removeGroup(bag, "red", uniqueFirst);
        String intermediate = snapshot(bag);
        removeGroup(bag, "blue", !uniqueFirst);
        return intermediate + " -> " + snapshot(bag);
    }

    private static void removeGroup(MultiSet<String> bag, String target, boolean unique) {
        if (unique) {
            Iterator<String> keys = bag.uniqueSet().iterator();
            while (keys.hasNext()) {
                if (target.equals(keys.next())) {
                    keys.remove();
                    return;
                }
            }
        } else {
            Iterator<MultiSet.Entry<String>> entries = bag.entrySet().iterator();
            while (entries.hasNext()) {
                if (target.equals(entries.next().getElement())) {
                    entries.remove();
                    return;
                }
            }
        }
        throw new IllegalStateException("Missing group " + target);
    }

    private static String snapshot(MultiSet<String> bag) {
        return bag.size() + "/" + bag.getCount("red") + "/" + bag.getCount("blue")
                + "/" + bag.isEmpty() + "/" + Arrays.toString(bag.toArray());
    }

    private static String nextAfterRemoval(String writer) {
        MultiSet<String> bag = new HashMultiSet<>();
        bag.add("k", 3);
        Iterator<String> reader = bag.iterator();
        String first = reader.next();
        switch (writer) {
        case "view-writer":
            removeGroup(bag, "k", false);
            break;
        case "direct-writer":
            bag.remove("k", 1);
            break;
        case "occurrence-writer":
            Iterator<String> other = bag.iterator();
            if (!"k".equals(other.next())) {
                throw new IllegalStateException("Writer did not reach k");
            }
            other.remove();
            break;
        default:
            throw new IllegalArgumentException(writer);
        }
        String state = first + "/" + bag.size() + "/" + bag.getCount("k") + "/";
        try {
            return state + reader.next();
        } catch (ConcurrentModificationException ex) {
            return state + ex.getClass().getName();
        }
    }
}
