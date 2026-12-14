import java.lang.reflect.Type;
import java.nio.charset.StandardCharsets;
import java.util.Collection;
import java.util.Deque;
import java.util.List;
import java.util.Queue;
import java.util.Set;
import jakarta.xml.bind.annotation.XmlAttribute;
import jakarta.xml.bind.annotation.XmlRootElement;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.converter.xml.Jaxb2CollectionHttpMessageConverter;
import org.springframework.mock.http.MockHttpInputMessage;

public class PublicCaller {
    @XmlRootElement(name = "item")
    public static class Item {
        @XmlAttribute public String id;
        public Item() {}
    }

    private static String id(Item item) {
        return item == null ? "null" : item.id;
    }

    public static String observe(String[] args) throws Exception {
        String row = args[0];
        String first = row.equals("2") ? "A" : "B";
        String second = row.equals("2") ? "B" : "A";
        String xml = "<list><item id='" + first + "'/><item id='" + second + "'/></list>";
        var message = new MockHttpInputMessage(xml.getBytes(StandardCharsets.UTF_8));
        Type type = switch (row) {
            case "1", "2" -> new ParameterizedTypeReference<Queue<Item>>() {}.getType();
            case "3" -> new ParameterizedTypeReference<List<Item>>() {}.getType();
            case "4" -> new ParameterizedTypeReference<Deque<Item>>() {}.getType();
            default -> throw new IllegalArgumentException();
        };
        var converter = new Jaxb2CollectionHttpMessageConverter<Collection<Item>>();
        Collection<Item> items = converter.read(type, null, message);
        String before = "size=" + items.size() + " set=" + (items instanceof Set<?>);
        if (row.equals("3")) {
            var list = (List<Item>) items;
            return before + " list=" + id(list.get(0)) + "," + id(list.get(1));
        }
        if (row.equals("4")) {
            before += " deque=" + (items instanceof Deque<?>);
            Deque<Item> deque;
            try {
                deque = (Deque<Item>) items;
            } catch (ClassCastException e) {
                return before + castFailure(e, items);
            }
            return before + " last=" + id(deque.removeLast()) + " first=" + id(deque.removeFirst())
                    + " empty=" + deque.isEmpty();
        }
        before += " queue=" + (items instanceof Queue<?>);
        Queue<Item> queue;
        try {
            queue = (Queue<Item>) items;
        } catch (ClassCastException e) {
            return before + castFailure(e, items);
        }
        return before + " polls=" + id(queue.poll()) + "," + id(queue.poll()) + "," + id(queue.poll())
                + " empty=" + queue.isEmpty();
    }

    private static String castFailure(ClassCastException e, Collection<Item> items) {
        return " cast=" + e.getClass().getName() + " cause=" + e.getCause() + " retained=" + items.size();
    }
}
