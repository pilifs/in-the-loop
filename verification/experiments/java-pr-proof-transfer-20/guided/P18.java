import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

public class P18 {
    public static void main(String[] args) {
        AtomicInteger connections = new AtomicInteger(), closes = new AtomicInteger();
        Flux<Integer> shared = Flux.<Integer>never().doOnSubscribe(s -> connections.incrementAndGet())
                .doOnCancel(closes::incrementAndGet).publish().refCount(1);
        for (int cycle = 0; cycle < 2; cycle++) {
            Disposable subscription = shared.subscribe();
            System.out.println("active" + cycle + "=" + connections.get() + "," + closes.get());
            subscription.dispose();
            System.out.println("disposed" + cycle + "=" + connections.get() + "," + closes.get());
        }
    }
}
