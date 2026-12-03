import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonPrimitive;
import java.util.ArrayList;
import java.util.List;

public class PublicCaller {
    static class Counted extends ArrayList<JsonElement> {
        int singles;
        int ranges;
        @Override public JsonElement remove(int index) {
            singles++;
            return super.remove(index);
        }
        @Override protected void removeRange(int start, int end) {
            ranges++;
            super.removeRange(start, end);
        }
    }

    public static String observe(String[] args) throws ReflectiveOperationException {
        if (args[0].startsWith("cost")) {
            int n = Integer.parseInt(args[0].substring(4));
            Counted delegate = new Counted();
            JsonArray array = new JsonArray();
            var field = JsonArray.class.getDeclaredField("elements");
            field.setAccessible(true);
            field.set(array, delegate);
            for (int i = 0; i < n; i++) array.add(i);
            array.asList().subList(1, n - 1).clear();
            return "single=" + delegate.singles + "|range=" + delegate.ranges + "|remaining=" + delegate;
        }
        JsonArray array = new JsonArray();
        for (int i = 0; i < 6; i++) array.add(i);
        List<JsonElement> list = array.asList();
        List<JsonElement> outer = list.subList(0, 6);
        List<JsonElement> inner = outer.subList(1, args[0].equals("empty") ? 1 : 5);
        inner.clear();
        String cleared = inner + "|" + outer + "|" + list + "|" + array;
        if (!args[0].equals("insert")) return cleared;
        inner.add(new JsonPrimitive(7));
        return cleared + " -> " + inner + "|" + outer + "|" + list + "|" + array;
    }
}
