import org.h2.mvstore.MVMap;
import org.h2.mvstore.MVStore;

public class P19 {
    public static void main(String[] args) {
        if (args[0].equals("write")) {
            try (MVStore store = new MVStore.Builder().fileName(args[1]).autoCommitDisabled().open()) {
                MVMap<String,String> data = store.openMap("public");
                data.put("value", "first");
                data.put("keep", "sentinel");
                store.commit();
                data.put("value", "second");
                store.commit();
            }
        } else {
            try (MVStore store = new MVStore.Builder().fileName(args[1]).readOnly().open()) {
                MVMap<String,String> data = store.openMap("public");
                System.out.println("value=" + data.get("value"));
                System.out.println("keep=" + data.get("keep"));
            }
        }
    }
}
