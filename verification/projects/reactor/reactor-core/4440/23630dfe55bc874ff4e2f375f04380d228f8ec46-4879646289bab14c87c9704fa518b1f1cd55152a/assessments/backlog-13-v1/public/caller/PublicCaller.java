import java.util.ArrayList;
import java.util.List;
import org.reactivestreams.Subscription;
import reactor.core.Disposable;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

public class PublicCaller {
    public static String observe(String[] args) {
        List<String> events = new ArrayList<>();
        Flux<Integer> shared = Flux.<Integer>never()
                .doOnSubscribe(s -> events.add("connect"))
                .doOnCancel(() -> events.add("disconnect"))
                .publish().refCount(1);
        if (args[0].equals("early")) {
            shared.subscribe(new BaseSubscriber<Integer>() {
                @Override protected void hookOnSubscribe(Subscription subscription) {
                    events.add("cancel");
                    cancel();
                    events.add("returned");
                }
            });
            events.add("next");
        }
        for (int i = 0; i < 2; i++) {
            Disposable active = shared.subscribe();
            events.add("active");
            active.dispose();
            events.add("disposed");
        }
        return String.join(" ", events);
    }
}
