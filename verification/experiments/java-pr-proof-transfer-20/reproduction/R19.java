import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.List;
import java.util.UUID;
import org.h2.mvstore.MVMap;
import org.h2.mvstore.MVStore;

public final class R19 {
    private static final String MAP = "independent-map";
    private static final String SENTINEL = "orchard-451";
    private static final String VM = UUID.randomUUID().toString();

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("order")) {
            checkOrdering();
            return;
        }
        if (args.length != 2 || !(args[0].equals("write") || args[0].equals("read"))) {
            throw new IllegalArgumentException("R19 write|read FILE or R19 order");
        }
        Path file = Path.of(args[1]);
        if (args[0].equals("write")) {
            if (Files.exists(file, LinkOption.NOFOLLOW_LINKS)
                    && (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS) || Files.size(file) != 0)) {
                throw new IllegalArgumentException("writer requires a new or empty disposable file");
            }
            try (MVStore store = new MVStore.Builder().fileName(file.toString()).autoCommitDisabled().open()) {
                MVMap<String, String> map = store.openMap(MAP);
                map.put("sentinel", SENTINEL);
                map.put("phase", "one");
                map.put("temporary", "one only");
                map.put("writer-vm", VM);
                long first = store.commit();
                check(first > 0 && "one".equals(map.get("phase")), "first version");
                check(SENTINEL.equals(map.get("sentinel")), "first sentinel");
                check("one".equals(map.put("phase", "two")), "old phase");
                check("one only".equals(map.remove("temporary")), "one-version key");
                long second = store.commit();
                check(second > first && "two".equals(map.get("phase")), "second version");
                check(SENTINEL.equals(map.get("sentinel")), "second sentinel");
                System.out.println("R19 write firstVersion=" + first + " secondVersion=" + second
                        + " phase=two sentinel=" + SENTINEL);
            }
        } else {
            if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS) || Files.size(file) == 0) {
                throw new IllegalArgumentException("reader requires the writer's disposable file");
            }
            try (MVStore store = new MVStore.Builder().fileName(file.toString()).readOnly().open()) {
                check(store.hasMap(MAP), "map missing on reopen");
                MVMap<String, String> map = store.openMap(MAP);
                String writer = map.get("writer-vm");
                check(writer != null && !writer.equals(VM), "reader must be a fresh JVM");
                check("two".equals(map.get("phase")), "latest phase on reopen");
                check(SENTINEL.equals(map.get("sentinel")), "persistent sentinel");
                check(!map.containsKey("temporary") && map.size() == 3, "unexpected keys on reopen");
                System.out.println("R19 read freshVm=true phase=two sentinel=" + map.get("sentinel")
                        + " temporary=absent keys=" + map.size());
            }
        }
    }

    private enum Event { PUBLISH, SYNC, MAKE_REUSABLE }

    private static boolean accepts(List<Event> events) {
        int published = 0;
        int durable = 0;
        boolean released = false;
        for (Event event : events) {
            switch (event) {
                case PUBLISH: published++; break;
                case SYNC: durable = published; break;
                case MAKE_REUSABLE:
                    if (published == 0 || durable != published) {
                        return false;
                    }
                    released = true;
                    break;
            }
        }
        return released;
    }

    private static void checkOrdering() {
        int accepted = 0;
        int rejected = 0;
        List<Event> good = List.of(Event.PUBLISH, Event.SYNC, Event.MAKE_REUSABLE);
        for (Event first : Event.values()) {
            for (Event second : Event.values()) {
                for (Event third : Event.values()) {
                    if (first == second || first == third || second == third) {
                        continue;
                    }
                    List<Event> order = List.of(first, second, third);
                    boolean actual = accepts(order);
                    check(actual == order.equals(good), "ordering mismatch " + order);
                    if (actual) {
                        accepted++;
                    } else {
                        rejected++;
                    }
                }
            }
        }
        check(!accepts(List.of(Event.PUBLISH, Event.SYNC, Event.PUBLISH, Event.MAKE_REUSABLE)), "stale sync");
        check(accepts(List.of(Event.PUBLISH, Event.SYNC, Event.PUBLISH, Event.SYNC, Event.MAKE_REUSABLE)),
                "fresh sync");
        check(accepted == 1 && rejected == 5, "permutation counts");
        System.out.println("R19 synthetic permutations=6 accepted=1 rejected=5 staleSync=rejected freshSync=accepted");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
