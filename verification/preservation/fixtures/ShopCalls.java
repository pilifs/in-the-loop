import java.util.ArrayList;
import java.util.List;
import org.springframework.kafka.core.KafkaTemplate;
import shop.QuoteEvent;
import shop.QuotesController;

/** This boundary records each attempted send at the call, with its topic, amount and quantity. */
public final class ShopCalls extends KafkaTemplate<String, QuoteEvent> {
    private final List<String> attempts = new ArrayList<>();
    @Override public Object send(String topic, QuoteEvent event) {
        attempts.add(topic + "/" + event.total() + "/" + event.quantity());
        return null;
    }
    public static void main(String[] args) {
        for (int quantity : new int[]{1, 100}) {
            ShopCalls broker = new ShopCalls();
            long result = new QuotesController(broker).quote(125, quantity);
            System.out.println(quantity + "|" + result + "|" + String.join(",", broker.attempts));
        }
    }
}
