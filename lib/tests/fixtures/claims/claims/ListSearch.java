package claims;

import java.util.ArrayList;
import java.util.List;

public class ListSearch {
    static class Query {
        int calls;

        public boolean equals(Object other) {
            calls++;
            return other == this || other instanceof String;
        }
    }

    public static boolean search() {
        Query q = new Query();
        ArrayList<Object> a = new ArrayList<>();
        a.add(null);
        a.add("first");
        a.add(q);
        a.add("last");
        if (!a.contains(q) || q.calls != 2 || a.indexOf(q) != 1 || q.calls != 4) return false;
        if (a.lastIndexOf(q) != 3 || q.calls != 5 || !a.containsAll(List.of(q)) || q.calls != 7) return false;
        if (!a.remove(q) || q.calls != 9 || a.get(1) != q) return false;
        if (a.indexOf(null) != 0 || !a.remove(null) || a.contains(null)) return false;
        return a.indexOf(q) == 0 && q.calls == 10;
    }

    public static boolean changed() {
        ArrayList<Object> a = new ArrayList<>();
        a.add(null);
        a.add(null);
        Query q = new Query() {
            public boolean equals(Object other) {
                a.set(1, "changed");
                return other instanceof String;
            }
        };
        if (a.indexOf(q) != 1) return false;
        a.set(0, "first");
        a.set(1, null);
        return a.remove(q) && "changed".equals(a.get(0));
    }

    public static boolean structural() {
        ArrayList<Object> a = new ArrayList<>();
        a.add("first");
        return a.contains(new Query() {
            public boolean equals(Object other) {
                a.clear();
                return true;
            }
        });
    }

    public static void main(String[] args) {
        if (!search() || !changed() || !structural()) throw new AssertionError();
    }
}
